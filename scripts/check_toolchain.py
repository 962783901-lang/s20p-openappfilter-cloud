from common import *
def main():
    gcc=list((WORK/'openwrt/staging_dir').glob('toolchain-*/bin/aarch64-openwrt-linux-musl-gcc'))
    require(len(gcc)==1,'Missing unique matching target compiler')
    cc=gcc[0]; version=run([str(cc),'-dumpfullversion'],capture=True)
    ld=cc.with_name('aarch64-openwrt-linux-musl-ld')
    linker=run([str(ld),'--version'],capture=True)
    banner=run([str(cc),'--version'],capture=True)
    dump(DIAG/'toolchain-check.json',{'gcc':version,'gcc_banner':banner,'ld':linker})
    require(version==TARGET['gcc'],'Wrong GCC version')
    require(re.search(r'\b2\.42\b',linker),'Wrong binutils version')
    require('r0-0d73406' in banner,'Compiler build revision differs from router; original toolchain provenance required')
    print('Compiler and linker match recorded target toolchain')
if __name__=='__main__': main()
