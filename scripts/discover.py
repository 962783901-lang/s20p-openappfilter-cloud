"""Investigate historical SDKs. An index match is a candidate, not compatibility proof."""
from common import *
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
import html

def fetch(url):
    try:
        req=urllib.request.Request(public_url(url), headers={'User-Agent':'s20p-oaf-audit'})
        with urllib.request.urlopen(req, timeout=35) as r:
            data=r.read(4*1024*1024).decode('utf-8','replace')
            return {'url':url,'status':r.status,'body':data}
    except Exception as e: return {'url':url,'error':str(e)}

def main():
    init()
    urls=[]
    for base in LOCK['sdk_search_bases']:
        urls.extend(urljoin(base,n) for n in ['', 'kmods/', 'version.buildinfo','feeds.buildinfo','sha256sums'])
    urls += [f"https://api.github.com/repos/immortalwrt/immortalwrt/commits/{LOCK['source']['commit']}",
             'https://api.github.com/repos/Yuzhii0718/immortalwrt-mt798x-6.6-padavanonly/releases?per_page=30'.split('?')[0],
             'https://api.github.com/repos/destan19/OpenAppFilter/releases']
    rows=list(ThreadPoolExecutor(8).map(fetch,urls))
    candidates=[]
    for row in rows:
        text=row.get('body','')
        if row['url'].endswith('kmods/'):
            for link in re.findall(r'href=["\']([^"\']+)',text):
                if TARGET['kernel_release'] in link and TARGET['abi'] in link:
                    candidates.append({'kind':'matching-kmods-index','url':urljoin(row['url'],html.unescape(link))})
        elif row['url'].endswith('/filogic/'):
            for link in re.findall(r'href=["\']([^"\']+)',text):
                if 'sdk' in link and re.search(r'\.(?:zst|xz|gz)$',link):
                    candidates.append({'kind':'sdk-unverified','url':urljoin(row['url'],html.unescape(link))})
    dump(DIAG/'discovery.json',{'checked_at':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
         'expected_kernel':TARGET['kernel_package'],'candidates':candidates,'responses':rows,
         'result':'No SDK is selected automatically. Verify its prepared kernel and provenance before locking.'})
    print('Discovery saved; candidate count:',len(candidates))

if __name__=='__main__': main()
