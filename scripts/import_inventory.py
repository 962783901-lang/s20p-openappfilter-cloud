"""Local-only import of allow-listed package versions and file hashes, never raw router config."""
from common import *
import sys

def main():
    require(len(sys.argv)==2,'Usage: python scripts/import_inventory.py private/inventory.txt')
    path=Path(sys.argv[1]);packages={};libs={};modules={};vermagic=None;board=None;kernel=None
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        fields=line.split('\t');kind=fields[0]
        if kind=='PKG' and len(fields)==3:
            require(re.fullmatch(r'[A-Za-z0-9+_.-]+',fields[1]) is not None,'Invalid package name')
            require(re.fullmatch(r'[A-Za-z0-9+_.~:-]+',fields[2]) is not None,'Invalid package version')
            packages[fields[1]]=fields[2]
        elif kind in ['LIB','MOD'] and len(fields)==3:
            name,value=fields[1:];require(Path(name).name==name and '/' not in name and '\\' not in name,'Invalid file basename')
            require(re.fullmatch(r'[0-9a-f]{64}',value) is not None,'Invalid file hash')
            dest=libs if kind=='LIB' else modules
            require(name not in dest or dest[name]==value,'Ambiguous file basename '+name);dest[name]=value
        elif kind=='VERMAGIC' and len(fields)==2:vermagic=fields[1]
        elif kind=='BOARD' and len(fields)==2:board=fields[1]
        elif kind=='KERNEL' and len(fields)==2:kernel=fields[1]
        elif kind=='NOTE':continue
        else:raise RuntimeError('Unknown inventory record; refusing to copy arbitrary text')
    require(board==TARGET['board'] and kernel==TARGET['kernel_release'],'Wrong router identity')
    require(packages.get('kernel')==TARGET['kernel_package'],'Router kernel package mismatch')
    require(libs and modules and vermagic,'Incomplete runtime evidence')
    require(vermagic.startswith(TARGET['kernel_release']+' ') and '\x00' not in vermagic,'Invalid runtime vermagic')
    TARGET.update(installed_packages=packages,runtime_libraries=libs,runtime_modules=modules,runtime_vermagic=vermagic)
    dump(ROOT/'config/target.json',TARGET)
    print('Imported only package versions, file hashes and module vermagic. Review git diff before committing.')
if __name__=='__main__':main()
