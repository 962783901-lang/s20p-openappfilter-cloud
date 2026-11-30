from pathlib import Path
import hashlib,json,sys

def verify(directory):
    path=Path(directory)
    marker=json.loads((path/'COMPATIBLE.json').read_text(encoding='utf-8'))
    assert marker.get('installable') is True
    assert marker.get('status')=='STATIC_VERIFIED_AWAITING_DEVICE_TEST'
    manifest=path/'SHA256SUMS'
    assert hashlib.sha256(manifest.read_bytes()).hexdigest()==marker['sha256sums_sha256']
    listed=set()
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest,name=line.split('  ',1)
        assert Path(name).name==name and '/' not in name and '\\' not in name
        assert hashlib.sha256((path/name).read_bytes()).hexdigest()==digest,'Checksum mismatch '+name
        listed.add(name)
    ipks=list(path.glob('*.ipk'))
    assert ipks and all(f.name in listed for f in ipks)
    evidence=json.loads((path/'verification.json').read_text(encoding='utf-8'))
    assert evidence.get('installable') is True and evidence.get('device_tested') is False
    assert evidence.get('kernel')=='6.6.158~06f02ebb77fcf1359d7fbdd53f80e5d3-r1'
    print('Downloaded artifact checksum verified. Static verification only; device test pending.')

if __name__=='__main__':verify(sys.argv[1])
