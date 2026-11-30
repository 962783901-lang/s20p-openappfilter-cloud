"""Audit the architecture-independent FlowLens IPK; does not authorize other packages."""
import argparse,hashlib,json
from pathlib import Path
from verify_ipk import read_ipk

def verify(path):
    package=read_ipk(path)
    metadata=package['metadata']
    if metadata.get('Package')!='luci-app-flowlens' or metadata.get('Architecture')!='all':
        raise ValueError('Unexpected package or architecture')
    dependencies={x.strip() for x in metadata.get('Depends','').split(',')}
    if dependencies!={'libc','nlbwmon','ip-full'}:
        raise ValueError('Unexpected runtime dependency set')
    required={'etc/config/flowlens','usr/libexec/rpcd/luci.flowlens',
              'usr/share/luci/menu.d/luci-app-flowlens.json',
              'usr/share/rpcd/acl.d/luci-app-flowlens.json',
              'www/luci-static/resources/view/flowlens/overview.js',
              'www/luci-static/resources/flowlens/dist/flowlens-app.js',
              'www/luci-static/resources/flowlens/dist/flowlens-app.css'}
    if not required<=set(package['files']):raise ValueError('Incomplete package')
    for name,item in package['files'].items():
        data=item['data'] or b''
        if name.endswith('.ko') or data.startswith(b'\x7fELF'):
            raise ValueError('Native binary or kernel module in LuCI package')
        if (item['data'] is not None or item['link']) and not name.startswith(
                ('etc/config/flowlens','usr/libexec/rpcd/luci.flowlens','usr/share/','www/')):
            raise ValueError('Unexpected payload path '+name)
    return {'status':'STATIC_VERIFIED_REQUIRES_DEVICE_DEPENDENCY_CHECK',
            'metadata':metadata,'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            'kernel_modules':False,'file_count':len(package['files'])}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('ipk');args=parser.parse_args()
    print(json.dumps(verify(args.ipk),indent=2))
