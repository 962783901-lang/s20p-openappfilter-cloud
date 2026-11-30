"""Public historical binaries used only to verify the unchanged router runtime."""
from common import *
import zipfile
from pathlib import PurePosixPath

def load_reference():
    spec=LOCK.get('public_runtime_reference')
    if not spec:return [],{}
    from verify_ipk import read_ipk,safe_name
    archive=download(spec,WORK/'downloads/original-public-bin.zip')
    root=WORK/'public-reference';root.mkdir(exist_ok=True)
    packages=[];libraries={};links={};seen={}
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            safe_name(entry.filename)
            name=PurePosixPath(entry.filename).name
            if not name.endswith('.ipk') or not name.startswith(('kmod-','lib')):continue
            require(entry.file_size<128*1024*1024,'Unexpected reference package size')
            data=z.read(entry)
            digest=hashlib.sha256(data).hexdigest()
            if name in seen:
                require(seen[name]==digest,'Ambiguous historical reference package')
                continue
            seen[name]=digest;path=root/name;path.write_bytes(data)
            package=read_ipk(path)
            require(package['metadata']['Architecture'] in [TARGET['architecture'],'all'],'Foreign reference package')
            packages.append(package)
            for filename,item in package['files'].items():
                base=Path(filename).name
                if item['data'] and item['data'].startswith(b'\x7fELF') and '.so' in base:
                    expected=TARGET['runtime_libraries'].get(base)
                    if expected==hashlib.sha256(item['data']).hexdigest():libraries[base]=item['data']
                elif item['link'] and base in TARGET['runtime_libraries']:
                    links[base]=Path(item['link']).name
    for _ in range(len(links)+1):
        for alias,target in links.items():
            if target in libraries and hashlib.sha256(libraries[target]).hexdigest()==TARGET['runtime_libraries'][alias]:
                libraries[alias]=libraries[target]
    dump(DIAG/'public-runtime-reference.json',{'archive_sha256':sha(archive),'packages_read':len(packages),
        'verified_library_names':sorted(libraries),'usage':'Validation only; never bundled or installed.'})
    return packages,libraries

