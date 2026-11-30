from common import *
import shutil, tarfile

def original_config_input(spec):
    if 'path' not in spec:
        return download(spec,WORK/'inputs/config.buildinfo')
    # Only recovered public build inputs under this allowlisted directory may be used.
    path=(ROOT/spec['path']).resolve()
    require(path.is_relative_to((ROOT/'config/historical').resolve()),'Original config path escapes public build inputs')
    require(path.is_file(),'Missing original public config')
    require(re.fullmatch(r'[0-9a-f]{64}',spec.get('sha256','')) is not None,'Missing original config SHA256')
    require(sha(path)==spec['sha256'],'Original config hash mismatch')
    require(spec.get('provenance'),'Missing original config provenance')
    return path


def validate_patch_scope(src):
    if src.get('extra_patches_complete'):return
    spec=src.get('kernel_patch_audit')
    require(spec is not None,'Confirmation that original custom patch set is complete')
    path=(ROOT/spec.get('path','')).resolve()
    require(path==ROOT.resolve()/'config/kernel-patch-audit.json','Unexpected kernel patch audit path')
    require(path.is_file() and sha(path)==spec.get('sha256'),'Kernel patch audit hash mismatch')
    audit=json.loads(path.read_text(encoding='utf-8'))
    require(audit.get('status')=='KERNEL_AND_OAF_DEPENDENCY_PATCH_SCOPE_AUDITED','Kernel patch audit incomplete')
    require(audit.get('source_commit')==src.get('commit'),'Patch audit source differs')
    require(audit.get('original_kernel_packages',0)>0 and not audit.get('missing_package_definitions') and not audit.get('unexpected_source_locations'),'Original module source coverage incomplete')
    require(len(audit.get('definitions',{}))==audit['original_kernel_packages'],'Original module source coverage count mismatch')
    require(audit.get('kernel_extra_patches')==src.get('patches',[]),'Locked kernel patches differ from audited scope')
    for relative,digest in audit.get('reference_documents',{}).items():
        ref=(ROOT/relative).resolve()
        require(ref.is_relative_to((ROOT/'config/historical').resolve()),'Patch audit reference escapes public inputs')
        require(ref.is_file() and sha(ref)==digest,'Historical audit reference hash mismatch')
    require(len(audit.get('reference_documents',{}))>=7,'Missing original audit references')


def verify_original_module_sources(tree):
    spec=LOCK['source'].get('kernel_patch_audit')
    if not spec:return
    validate_patch_scope(LOCK['source'])
    audit=json.loads((ROOT/spec['path']).read_text(encoding='utf-8'))
    index={};source=None
    for line in (tree/'tmp/.packageinfo').read_text(encoding='utf-8').splitlines():
        if line.startswith('Source-Makefile: '):source=line.split(': ',1)[1]
        if line.startswith('Package: '):index[line.split(': ',1)[1]]=source
    mismatch={name:{'expected':expected,'actual':index.get(name)} for name,expected in audit['definitions'].items() if index.get(name)!=expected}
    dump(DIAG/'original-module-source-coverage.json',{'original_kernel_packages':audit['original_kernel_packages'],'mismatches':mismatch})
    require(not mismatch,'Original kernel module package source definitions changed')


def validate_lock(mode):
    missing=[]
    if mode=='sdk':
        sdk=LOCK.get('sdk')
        if not sdk: missing.append('No verified historical SDK locked')
        else:
            for k in ['url','sha256','provenance','source_commit','kernel_directory']:
                if not sdk.get(k): missing.append('sdk.'+k)
            if sdk.get('source_commit')!=LOCK['source']['commit']: missing.append('SDK source does not match original source')
    else:
        src=LOCK['source']
        if not src.get('original_config'): missing.append('Original public top-level config.buildinfo URL and SHA256')
        if not src.get('feeds'): missing.append('Original feeds.buildinfo full commit pins')
        if mode!='reconstruct':
            try:validate_patch_scope(src)
            except RuntimeError as e:missing.append(str(e))
        for f in src.get('feeds',[]):
            require(re.fullmatch(r'[A-Za-z0-9_-]+',f['name']), 'Invalid feed name')
            public_url(f['url'])
            require(re.fullmatch(r'[0-9a-f]{40}',f['commit']), 'Feed must use full commit')
        if src.get('feeds') and 'luci' not in [f['name'] for f in src['feeds']]: missing.append('Pinned luci feed')
    if missing:
        raise RuntimeError('Cannot reproduce original build environment:\n- '+'\n- '.join(missing))

def main(mode):
    init(); validate_lock(mode)
    require(mode in ['source','sdk','reconstruct'],'Unknown build mode')
    if mode=='reconstruct':
        dump(DIAG/'reconstruction-only.json',{'publication_allowed':False,'reason':'Original custom source completeness remains unconfirmed; exploratory build only. All ABI/toolchain/config checks remain enforced.'})
    tree=WORK/'openwrt'
    require(not tree.exists(),'Use a fresh runner / .work directory')
    if mode=='sdk':
        sdk=LOCK['sdk']; archive=download(sdk,WORK/'downloads/sdk.tar')
        extracted=WORK/'sdk-extracted'; extracted.mkdir()
        if sdk['url'].endswith('.zst'):
            unpacked=WORK/'sdk.tar'
            with unpacked.open('wb') as out: subprocess.run(['zstd','-dc',str(archive)],stdout=out,check=True)
            archive=unpacked
        with tarfile.open(archive) as tf: tf.extractall(extracted,filter='data')
        dirs=[x for x in extracted.iterdir() if x.is_dir()]
        require(len(dirs)==1,'Unexpected SDK archive layout'); dirs[0].rename(tree)
        kdir=(tree/sdk['kernel_directory']).resolve()
        require(kdir.is_relative_to(tree.resolve()),'SDK kernel path escapes tree')
        for name in ['.config','.config.set','.vermagic','Module.symvers','vmlinux','include/config/kernel.release']:
            require((kdir/name).is_file(),'SDK lacks prepared kernel evidence '+name+'; use source mode')
        # A historical SDK still needs immutable feeds for the matching LuCI make rules/dependencies.
        require(LOCK['source'].get('feeds'),'Lock original feed commits before using SDK')
    else:
        checkout(LOCK['source'],tree)
        for i,patch in enumerate(LOCK['source']['patches']):
            f=download(patch,WORK/f'inputs/patch-{i}.patch')
            run(['git','apply','--check',str(f)],cwd=tree)
            run(['git','apply',str(f)],cwd=tree)
        cfg=original_config_input(LOCK['source']['original_config'])
        shutil.copy2(cfg,tree/'.config')
    # No runtime router configuration is read or uploaded here.
    feeds=LOCK['source']['feeds']
    (tree/'feeds.conf').write_text(''.join(f"src-git {f['name']} {f['url']}^{f['commit']}\n" for f in feeds))
    run(['./scripts/feeds','update','-a'],cwd=tree)
    for f in feeds:
        require(run(['git','rev-parse','HEAD'],cwd=tree/'feeds'/f['name'],capture=True)==f['commit'],'Feed pin mismatch')
    run(['./scripts/feeds','install','-a'],cwd=tree)
    # Remove only feed symlinks whose package definitions collide with the pinned OAF checkout.
    for feed in (tree/'package/feeds').glob('*'):
        for entry in feed.iterdir():
            if entry.name in {'appfilter','luci-app-appfilter','luci-app-oaf','oaf','open-app-filter'}:
                require(entry.is_symlink(),'Unexpected non-symlink conflicting OAF package'); entry.unlink()
    oaf=tree/'package/OpenAppFilter'; checkout(LOCK['oaf'],oaf)
    from patch_oaf_ui import patch_template
    patch_template(oaf/'luci-app-oaf/luasrc/view/admin_network/user_status.htm',
                   (ROOT/'config/oaf-ui-layout.css').read_text(encoding='utf-8'))
    # Select modules without building firmware images. Upstream source remains unchanged.
    with (tree/'.config').open('a') as out:
        out.write('\nCONFIG_PACKAGE_kmod-oaf=m\nCONFIG_PACKAGE_appfilter=m\nCONFIG_PACKAGE_luci-app-oaf=m\nCONFIG_PACKAGE_luci-i18n-oaf-zh-cn=m\nCONFIG_CCACHE=y\n')
    # Feed installation scans packages before OAF is added. Invalidate generated
    # metadata so the new package definitions cannot be hidden by the old scan.
    if (tree/'tmp').exists():shutil.rmtree(tree/'tmp')
    run(['make','defconfig'],cwd=tree)
    shutil.copy2(tree/'.config',DIAG/'generated-top-level.config')
    for name in ['.packageinfo','.config-package.in']:
        if (tree/'tmp'/name).is_file():shutil.copy2(tree/'tmp'/name,DIAG/('generated'+name))
    verify_original_module_sources(tree)
    cfg=config_values((tree/'.config').read_text(encoding='utf-8'))
    for k in ['CONFIG_TARGET_mediatek','CONFIG_TARGET_mediatek_filogic']:
        require(cfg.get(k)=='y','Wrong target after defconfig: '+k)
    require(cfg.get('CONFIG_TARGET_ARCH_PACKAGES')=='"'+TARGET['architecture']+'"','Wrong package architecture')
    for option in ['CONFIG_EXTERNAL_KERNEL_TREE','CONFIG_KERNEL_GIT_CLONE_URI','CONFIG_KERNEL_GIT_REF']:
        require(cfg.get(option,'""') in ['""','n'],'Unpinned external kernel source option: '+option)
    require(cfg.get('CONFIG_PACKAGE_kmod-oaf') in ['m','y'],'OAF kmod was not selected')
    if mode in ['source','reconstruct']:
        require('LINUX_VERSION-6.6 = .158' in (tree/'include/kernel-6.6').read_text(encoding='utf-8'),'Wrong kernel source version')
        require('Device/supergateway_s20p' in (tree/'target/linux/mediatek/image/filogic.mk').read_text(encoding='utf-8'),'Missing S20P device definition')
    dump(DIAG/'provenance.json',{'mode':mode,'source':LOCK['source'],'oaf':LOCK['oaf'],'sdk':LOCK.get('sdk'),
        'build_config_sha256':sha(tree/'.config'),'workflow_commit':os.environ.get('GITHUB_SHA'),
        'workflow_run':os.environ.get('GITHUB_RUN_ID')})
    print('Pinned source environment is ready')

if __name__=='__main__':
    import sys
    main(sys.argv[1])
