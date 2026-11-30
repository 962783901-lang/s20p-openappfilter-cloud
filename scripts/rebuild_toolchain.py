"""Rebuild the original compiler at its real source revision; never rewrite its banner."""
from common import *
import shutil

def main():
    init();tree=WORK/'openwrt';spec=LOCK['toolchain_source'];revision=spec['commit']
    require(re.fullmatch(r'[0-9a-f]{40}',revision),'Full toolchain source commit required')
    head=run(['git','rev-parse','HEAD'],cwd=tree,capture=True)
    require(head==LOCK['source']['commit'],'Unexpected kernel source HEAD')
    run(['git','fetch','--depth=1','origin',revision],cwd=tree)
    # The source comparison must show no changes outside kernel patches.
    changed=run(['git','diff','--name-only',revision,head],cwd=tree,capture=True).splitlines()
    require(changed and all(n.startswith('target/linux/mediatek/patches-6.6/') for n in changed),
            'Toolchain revision comparison changes non-kernel files; review required')
    dump(DIAG/'toolchain-source-comparison.json',{'toolchain_commit':revision,'kernel_commit':head,'changed_paths':changed})
    saved=(tree/'.config').read_bytes()
    try:
        run(['git','checkout','--detach',revision],cwd=tree)
        run(['make','defconfig'],cwd=tree)
        jobs=os.environ.get('BUILD_JOBS','2')
        for target in ['tools/install','toolchain/install']:
            run(['make','-j'+jobs,target,'V=s'],cwd=tree)
    finally:
        run(['git','checkout','--detach',head],cwd=tree)
        (tree/'.config').write_bytes(saved)
        run(['make','defconfig'],cwd=tree)
    from check_toolchain import main as check
    check()

if __name__=='__main__':main()
