from common import *
import hashlib

def find_kernel():
    root=WORK/'openwrt'
    hits=list(root.glob('build_dir/target-*/linux-mediatek_filogic/linux-'+TARGET['kernel_release']))
    if LOCK.get('sdk'):
        candidate=root/LOCK['sdk']['kernel_directory']
        if candidate.is_dir() and candidate not in hits: hits.append(candidate)
    require(len(hits)==1,'Expected exactly one prepared matching kernel tree')
    return hits[0]

def main(abi_only=False):
    init(); k=find_kernel()
    for f in ['.config','.config.set','.vermagic']:
        require((k/f).is_file(),'Missing generated kernel evidence '+f)
    import shutil
    for name in ['.config','.config.set','.vermagic']:
        shutil.copy2(k/name,DIAG/('generated-kernel'+name))
    text=(k/'.config.set').read_text(encoding='utf-8')
    # Exactly the pinned include/kernel-defaults.mk rule: grep '=[ym]' | LC_ALL=C sort | mkhash md5.
    lines=[l for l in text.splitlines() if re.search(r'=[ym]',l)]
    calculated=hashlib.md5(('\n'.join(sorted(lines,key=lambda x:x.encode()))+'\n').encode()).hexdigest()
    observed=(k/'.vermagic').read_text(encoding='utf-8').strip()
    abi_report={'calculated_abi':calculated,'generated_abi':observed,'expected_abi':TARGET['abi']}
    dump(DIAG/'kernel-abi.json',abi_report)
    require(calculated==observed==TARGET['abi'],'Natural ABI mismatch; do not alter .vermagic, .config.set or dependencies')
    if abi_only:
        print('Natural kernel ABI matches; complete configuration check follows kernel compilation')
        return k
    require((k/'include/config/kernel.release').is_file(),'Missing generated kernel release')
    actual_cfg=(k/'.config').read_text(encoding='utf-8')
    digest=hashlib.sha256(normalized_config(actual_cfg)).hexdigest()
    values=config_values(actual_cfg)
    report={**abi_report,'config_normalized_sha256':digest,'expected_config_sha256':TARGET['runtime_config_normalized_sha256'],
      'kernel_release':(k/'include/config/kernel.release').read_text(encoding='utf-8').strip(),
      'required_config':{name:values.get(name,'n') for name in TARGET['required_config']}}
    dump(DIAG/'kernel-check.json',report)
    require(report['kernel_release']==TARGET['kernel_release'],'Kernel release mismatch')
    require(digest==TARGET['runtime_config_normalized_sha256'],'Generated complete kernel configuration differs from router reference')
    for name,value in TARGET['required_config'].items(): require(values.get(name,'n')==value,'Kernel option mismatch '+name)
    print('Natural kernel ABI and complete normalized configuration match')
    return k

if __name__=='__main__':
    import sys
    main(len(sys.argv)>1 and sys.argv[1]=='abi')
