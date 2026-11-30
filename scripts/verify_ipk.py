"""Fail-closed static validation. No execution of package scripts or router access."""
from common import *
from check_kernel import main as check_kernel
from check_toolchain import main as check_toolchain
import hashlib, io, shutil, tarfile, tempfile
from pathlib import PurePosixPath
from elftools.elf.elffile import ELFFile

CORE={'kernel','libc','busybox','opkg','base-files','firewall4','netifd','ubus','rpcd','uci','procd'}

def ar_members(data):
    require(data.startswith(b'!<arch>\n'),'Invalid ar magic')
    offset=8; members={}
    while offset < len(data):
        header=data[offset:offset+60]
        require(len(header)==60 and header[58:60]==b'`\n','Invalid ar header')
        size=int(header[48:58]); name=header[:16].decode().strip().rstrip('/')
        offset+=60; require(offset+size<=len(data),'Truncated ar member')
        require(name not in members,'Duplicate ar member')
        members[name]=data[offset:offset+size];offset+=size+(size%2)
    return members

def safe_name(name):
    path=PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts,'Unsafe archive path: '+name)
    return str(path).removeprefix('./')

def tar_members(data):
    result={}
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:*') as tf:
        for m in tf:
            name=safe_name(m.name)
            if name=='.':continue
            require(name not in result,'Duplicate tar member '+name)
            require(not m.isdev() and not m.isfifo(),'Unexpected device entry')
            if m.issym() or m.islnk():
                # Installed links may be absolute into target root; never extract them on the host.
                # Resolve in the router root without following any host filesystem link.
                target=PurePosixPath(m.linkname)
                parts=[] if target.is_absolute() or m.islnk() else list(PurePosixPath(name).parent.parts)
                for part in target.parts:
                    if part in ['/', '.', '']:continue
                    if part=='..':
                        require(parts,'Unsafe archive link')
                        parts.pop()
                    else:parts.append(part)
            result[name]={'mode':m.mode,'link':m.linkname if m.issym() or m.islnk() else None,
                          'data':tf.extractfile(m).read() if m.isfile() else None}
    return result

def parse_control(text):
    result={};key=None
    for line in text.splitlines():
        if line.startswith((' ','\t')):
            require(key is not None,'Malformed folded control field');result[key]+=' '+line.strip()
        elif ':' in line:
            key,value=line.split(':',1);require(key not in result,'Duplicate control field');result[key]=value.strip()
    for key in ['Package','Version','Architecture']:require(result.get(key),'Missing control '+key)
    return result

def read_ipk(path):
    data=Path(path).read_bytes()
    members=ar_members(data) if data.startswith(b'!<arch>\n') else {n:m['data'] for n,m in tar_members(data).items()}
    require(members.get('debian-binary',b'').strip()==b'2.0','Unsupported IPK container')
    controls=[v for n,v in members.items() if n.startswith('control.tar.')]
    payloads=[v for n,v in members.items() if n.startswith('data.tar.')]
    require(len(controls)==len(payloads)==1,'IPK must have one control and one data archive')
    control=tar_members(controls[0]);payload=tar_members(payloads[0])
    require('control' in control and control['control']['data'],'Missing control content')
    meta=parse_control(control['control']['data'].decode())
    return {'path':Path(path),'metadata':meta,'control':control,'files':payload}

def version_ok(installed,op,required):
    if not op:return True
    # opkg's Debian-style version ordering; do not compare versions lexicographically.
    op={'=':'eq','>':'gt','<':'lt','>=':'ge','<=':'le','>>':'gt','<<':'lt'}.get(op)
    require(op is not None,'Unsupported version relation')
    return subprocess.run(['dpkg','--compare-versions',installed,op,required],capture_output=True).returncode==0

def dependencies(meta):
    result=[]
    for clause in meta.get('Depends','').split(','):
        if not clause.strip():continue
        choices=[]
        for choice in clause.split('|'):
            m=re.fullmatch(r'\s*([A-Za-z0-9+_.-]+)(?:\s*\(\s*([<>=]+)\s*([^()\s]+)\s*\))?\s*',choice)
            require(m is not None,'Unsupported dependency syntax '+clause)
            choices.append(m.groups())
        result.append(choices)
    return result

def module_info(data):
    elf=ELFFile(io.BytesIO(data))
    require(elf['e_machine']=='EM_AARCH64' and elf.elfclass==64 and elf.little_endian,'Module is not little-endian AArch64 ELF64')
    require(elf['e_type']=='ET_REL','Module must be relocatable ELF')
    section=elf.get_section_by_name('.modinfo');require(section is not None,'Missing module metadata')
    info={}
    for line in section.data().split(b'\0'):
        if b'=' in line:
            key,value=line.split(b'=',1);info[key.decode()]=value.decode()
    symtab=elf.get_section_by_name('.symtab');require(symtab is not None,'Missing kernel module symbol table')
    undefined={s.name for s in symtab.iter_symbols() if s.name and s['st_shndx']=='SHN_UNDEF' and s['st_info']['bind']!='STB_WEAK'}
    return info,undefined

def exported_symbols(data):
    elf=ELFFile(io.BytesIO(data));dyn=elf.get_section_by_name('.dynsym')
    if not dyn:return set()
    return {s.name for s in dyn.iter_symbols() if s.name and s['st_shndx']!='SHN_UNDEF' and s['st_info']['bind'] in ['STB_GLOBAL','STB_WEAK']}

def main():
    init()
    from prepare import validate_lock
    validate_lock('sdk' if os.environ.get('MODE')=='sdk' else 'source')
    require(os.environ.get('MODE')!='reconstruct','Reconstruction runs cannot publish installable packages')
    out=ROOT/'deliverables'
    require(not out.exists(),'Refusing stale delivery directory')
    k=check_kernel();check_toolchain()
    require(TARGET.get('runtime_vermagic'),'Missing real vermagic from an existing router module')
    require(TARGET.get('installed_packages'),'Missing sanitized installed package/version inventory')
    require(TARGET.get('runtime_libraries'),'Missing router shared-library hash inventory')
    require((k/'Module.symvers').is_file() and (k/'Module.symvers').stat().st_size>0,'Missing kernel Module.symvers')
    exports={}
    for line in (k/'Module.symvers').read_text(encoding='utf-8').splitlines():
        parts=line.split()
        if len(parts)>=4:exports[parts[1]]={'provider':parts[2],'license':parts[3], 'namespace':parts[4] if len(parts)>4 else ''}
    packages={}
    for f in (WORK/'openwrt/bin').rglob('*.ipk'):
        pkg=read_ipk(f);name=pkg['metadata']['Package']
        require(name not in packages,'Ambiguous duplicate package '+name);packages[name]=pkg
    require({'kmod-oaf','appfilter','luci-app-oaf'}<=packages.keys(),'Incomplete OAF package set')
    from public_runtime_reference import load_reference
    original_packages,original_libraries=load_reference()
    selected={};installed=TARGET['installed_packages'];visiting=set()
    def select(name):
        if name in selected:return
        require(name not in CORE,'Refusing to bundle/upgrade core system package '+name)
        require(name in packages,'Missing dependency package '+name)
        require(name not in visiting,'Dependency cycle '+name);visiting.add(name)
        pkg=packages[name];m=pkg['metadata']
        require(m['Architecture'] in [TARGET['architecture'],'all'],'Wrong package architecture '+name)
        require(not any(k in m for k in ['Pre-Depends']),'Unimplemented pre-dependency semantics')
        for choices in dependencies(m):
            satisfied=False
            for dep,op,ver in choices:
                if dep=='kernel':
                    require(op=='=' and ver==TARGET['kernel_package'],'Kernel dependency mismatch '+name)
                    satisfied=True;break
                if dep in installed and version_ok(installed[dep],op,ver):satisfied=True;break
            if satisfied:continue
            for dep,op,ver in choices:
                if dep in packages and dep not in CORE and version_ok(packages[dep]['metadata']['Version'],op,ver):
                    select(dep);satisfied=True;break
            require(satisfied,'Unresolved dependency for '+name+': '+str(choices))
        visiting.remove(name);selected[name]=pkg
    for name in ['kmod-oaf','appfilter','luci-app-oaf']:select(name)
    for name in packages:
        if name.startswith('luci-i18n-oaf-zh-cn'):select(name)
    # Resolve all kernel undefined symbols; kernel modules outside vmlinux must be present in package closure.
    modules={}; reports=[]; user_elf=[]
    for name,pkg in selected.items():
        for filename,entry in pkg['files'].items():
            data=entry['data']
            if not data:continue
            if filename.endswith('.ko'):
                info,undefined=module_info(data)
                require(filename.startswith('lib/modules/'+TARGET['kernel_release']+'/'),'Wrong module install path')
                require(info.get('vermagic')==TARGET['runtime_vermagic'],'Module vermagic mismatch '+filename)
                modules[Path(filename).stem]={'package':name,'info':info,'undefined':undefined}
            elif data.startswith(b'\x7fELF'):
                elf=ELFFile(io.BytesIO(data))
                require(elf['e_machine']=='EM_AARCH64' and elf.elfclass==64 and elf.little_endian,'Foreign ELF '+filename)
                require(elf['e_type'] in ['ET_EXEC','ET_DYN'],'Unexpected userspace ELF '+filename)
                user_elf.append((name,filename,data))
        if name.startswith('kmod-'):
            require(any(dep=='kernel' and op=='=' and ver==TARGET['kernel_package'] for group in dependencies(pkg['metadata']) for dep,op,ver in group),'Missing exact kernel dependency '+name)
        reports.append({'metadata':pkg['metadata'],'sha256':sha(pkg['path']),
          'files':list(pkg['files']),
          'package_scripts':{n:hashlib.sha256(m['data']).hexdigest() for n,m in pkg['control'].items() if n!='control' and m['data']}})
    require('oaf' in modules,'No OAF module in package payload')
    for name,module in modules.items():
        missing=module['undefined']-exports.keys()
        require(not missing,'Unresolved kernel symbols '+str(sorted(missing)))
        for symbol in module['undefined']:
            export=exports[symbol];provider=Path(export['provider']).stem
            if provider!='vmlinux' and provider not in modules:
                proven=False
                for existing in list(packages.values())+original_packages:
                    meta=existing['metadata']
                    if installed.get(meta['Package'])!=meta['Version']:continue
                    if not any(dep=='kernel' and op=='=' and ver==TARGET['kernel_package'] for group in dependencies(meta) for dep,op,ver in group):continue
                    for filename,item in existing['files'].items():
                        if Path(filename).name==provider+'.ko' and item['data']:
                            expected=TARGET.get('runtime_modules',{}).get(provider+'.ko')
                            if expected==hashlib.sha256(item['data']).hexdigest():
                                info,_=module_info(item['data'])
                                proven=info.get('vermagic')==TARGET['runtime_vermagic']
                require(proven,'Unproven installed symbol provider '+provider+' for '+symbol)
            if 'GPL' in export['license']:
                require(module['info'].get('license') in ['GPL','GPL v2','Dual BSD/GPL','Dual MIT/GPL','Dual MPL/GPL'],'GPL-only export license mismatch')
            if export['namespace']:
                require(export['namespace'] in module['info'].get('import_ns','').split(','),'Missing exported symbol namespace')
    # Validate shared libraries using exact on-device hashes, not architecture alone.
    tree=WORK/'openwrt';staging=list((tree/'staging_dir').glob('target-*'))
    require(len(staging)==1,'Ambiguous target staging directory')
    library_index={}
    for lib in (list(staging[0].glob('lib/*.so*'))+list(staging[0].glob('usr/lib/*.so*'))):
        if lib.is_file():library_index[lib.name]=lib
    packaged_libs={}
    for pkg in selected.values():
        for fn,item in pkg['files'].items():
            if item['data'] and item['data'].startswith(b'\x7fELF') and '.so' in Path(fn).name:
                packaged_libs[Path(fn).name]=item['data']
        for fn,item in pkg['files'].items():
            if item['link'] and Path(item['link']).name in packaged_libs:
                packaged_libs[Path(fn).name]=packaged_libs[Path(item['link']).name]
    def get_library(name):
        if name in packaged_libs:return packaged_libs[name]
        require(name in TARGET['runtime_libraries'],'Missing runtime library hash '+name)
        if name in original_libraries:
            data=original_libraries[name]
            require(hashlib.sha256(data).hexdigest()==TARGET['runtime_libraries'][name],'Public runtime library hash mismatch '+name)
            return data
        require(name in library_index,'Missing matching staged shared library '+name)
        lib=library_index[name]
        require(sha(lib)==TARGET['runtime_libraries'][name],'Runtime shared library content differs: '+name)
        return lib.read_bytes()
    def closure(data,seen):
        elf=ELFFile(io.BytesIO(data));dynamic=elf.get_section_by_name('.dynamic');result=[]
        if dynamic:
            for tag in dynamic.iter_tags():
                if tag.entry.d_tag=='DT_NEEDED' and tag.needed not in seen:
                    seen.add(tag.needed);lib=get_library(tag.needed);result.append(lib);result.extend(closure(lib,seen))
        return result
    for name,filename,data in user_elf:
        elf=ELFFile(io.BytesIO(data));libraries=closure(data,set())
        for segment in elf.iter_segments():
            if segment['p_type']=='PT_INTERP':
                interpreter=segment.get_interp_name()
                require(interpreter=='/lib/ld-musl-aarch64.so.1','Wrong ELF interpreter')
                get_library(Path(interpreter).name)
        require(elf.get_section_by_name('.gnu.version_r') is None,'Versioned dynamic symbols require an additional verifier')
        exported=set().union(*(exported_symbols(b) for b in libraries)) if libraries else set()
        sym=elf.get_section_by_name('.dynsym')
        if sym:
            undefined={s.name for s in sym.iter_symbols() if s.name and s['st_shndx']=='SHN_UNDEF' and s['st_info']['bind']!='STB_WEAK'}
            require(undefined<=exported,'Unresolved user-space symbols '+filename+': '+str(sorted(undefined-exported)))
    result={'status':'STATIC_VERIFIED_AWAITING_DEVICE_TEST','installable':True,'device_tested':False,
      'kernel':TARGET['kernel_package'],'kernel_modules':{n:{'metadata':v['info'],'undefined_symbols':sorted(v['undefined'])} for n,v in modules.items()},
      'packages':reports,'symbol_crc_verified':False,'note':'CONFIG_MODVERSIONS is off; no symbol CRC claim. Runtime load, nftables/flow-offload behavior and performance remain untested.'}
    # Only publish after every package and symbol check succeeds. Build artifacts stay isolated otherwise.
    staging_out=WORK/'verified-delivery';staging_out.mkdir()
    for pkg in selected.values():shutil.copy2(pkg['path'],staging_out/pkg['path'].name)
    dump(staging_out/'verification.json',result)
    shutil.copy2(ROOT/'INSTALL.md',staging_out/'INSTALL.md')
    report_text='# S20P OpenAppFilter 云端构建报告\n\n静态验证通过，待实机验证。\n\n'
    report_text+='kernel: `'+TARGET['kernel_package']+'`\n\n'
    report_text+='Actions run: '+os.environ.get('GITHUB_RUN_ID','unknown')+'\n\n'
    report_text+='主源码 / feeds / 补丁 / SDK / OAF 的完整提交与来源：见 provenance.json。\n\n'
    report_text+='全部包 SHA256、control 元数据、文件清单、模块 vermagic 与符号：见 verification.json。\n\n'
    report_text+='ABI 按原规则自然生成；完整内核配置指纹、工具链、运行库哈希和用户态强符号检查已通过。\n\n'
    report_text+='CONFIG_MODVERSIONS 未开启，未验证符号 CRC。实机安装、模块加载、DPI、firewall4、卸载加速及性能尚未测试。\n\n'
    report_text+='实际命令和原始输出见相同运行的 diagnostics 工件 logs；构建宿主工具版本见 diagnostics/runner.txt。\n'
    (staging_out/'BUILD_REPORT.md').write_text(report_text,encoding='utf-8')
    shutil.copy2(DIAG/'provenance.json',staging_out/'provenance.json')
    order=[p['path'].name for p in selected.values()]
    (staging_out/'install-order.txt').write_text('\n'.join(order)+'\n')
    sums=''.join(sha(f)+'  '+f.name+'\n' for f in sorted(staging_out.iterdir()) if f.is_file())
    (staging_out/'SHA256SUMS').write_text(sums)
    dump(staging_out/'COMPATIBLE.json',{'status':result['status'],'installable':True,'sha256sums_sha256':sha(staging_out/'SHA256SUMS')})
    staging_out.rename(out)
    print('STATIC VERIFIED; device test pending. Delivery directory:',out)

if __name__=='__main__':main()
