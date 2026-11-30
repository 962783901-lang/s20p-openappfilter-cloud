"""GitHub operations after user login, using existing Git Credential Manager; never prints credentials."""
from pathlib import Path
import argparse,datetime,io,json,os,re,subprocess,time,urllib.request,urllib.error,uuid,zipfile
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.work/github-repo.json'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class GitHub:
    def __init__(self):
        env=os.environ.copy();env.update(GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='Never')
        result=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,env=env,timeout=25)
        if result.returncode:raise RuntimeError('GitHub login required: git credential-manager github login --device --no-ui')
        fields=dict(l.split('=',1) for l in result.stdout.splitlines() if '=' in l)
        self.token=fields.get('password')
        if not self.token:raise RuntimeError('No existing GitHub credential')
        self.opener=urllib.request.build_opener(NoRedirect)
    def request(self,path,method='GET',body=None,binary=False):
        url='https://api.github.com'+path
        req=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,
            headers={'Authorization':'Bearer '+self.token,'User-Agent':'s20p-oaf-cloud-build',
             'Accept':'application/vnd.github+json','Content-Type':'application/json','X-GitHub-Api-Version':'2022-11-28'},method=method)
        try:
            with self.opener.open(req,timeout=60) as response:data=response.read()
        except urllib.error.HTTPError as e:
            if binary and e.code in [301,302,303,307,308]:
                target=e.headers.get('Location','')
                if not target.startswith('https://'):raise RuntimeError('Refusing insecure download redirect')
                # GitHub's artifact store is another host. Never forward the Authorization header.
                with urllib.request.urlopen(target,timeout=120) as response:return response.read()
            raise RuntimeError('GitHub API HTTP '+str(e.code)+' for '+path.split('?')[0]) from None
        if binary:return data
        return json.loads(data) if data else None

def git(*args):
    result=subprocess.run(['git',*args],cwd=ROOT,text=True,check=True,capture_output=True)
    return result.stdout.strip()

def state():
    if not STATE.exists():raise RuntimeError('Publish this project first')
    return json.loads(STATE.read_text(encoding='utf-8'))

def publish(api,name):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',name):raise RuntimeError('Invalid repository name')
    subprocess.run([__import__('sys').executable,'scripts/check-local.py'],cwd=ROOT,check=True)
    account=api.request('/user');owner=account['login'];full=owner+'/'+name
    allowed=['.github','.gitattributes','.gitignore','config','scripts','tests','README.md','BUILD_REPORT.md','BLOCKERS.md','INSTALL.md','requirements-local.txt']
    if not (ROOT/'.git').exists():git('init','--initial-branch=main')
    git('add','--',*allowed)
    staged=git('ls-files').splitlines()
    if any(x.startswith(('private/','工作文件/','.work/','deliverables/')) or x.endswith(('.ipk','.gz','.key','.pem')) for x in staged):
        raise RuntimeError('Unexpected private file in index')
    changed=subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT).returncode
    if changed:
        git('-c','user.name='+owner,'-c',f"user.email={account['id']}+{owner}@users.noreply.github.com",'commit','-m','Add fail-closed S20P OpenAppFilter cloud build')
    if STATE.exists():
        data=state()
        if data['full_name']!=full:raise RuntimeError('Existing project is linked to a different repository')
        repo=api.request('/repos/'+full)
        if not repo['private']:raise RuntimeError('Existing repository is not private')
    else:
        repo=api.request('/user/repos','POST',{'name':name,'private':True,'description':'S20P OAF strict kernel 6.6.158 / ABI cloud cross-build','auto_init':False})
        STATE.parent.mkdir(parents=True,exist_ok=True)
        STATE.write_text(json.dumps({'full_name':repo['full_name'],'html_url':repo['html_url']},indent=2)+'\n',encoding='utf-8')
    remotes=git('remote').splitlines()
    url='https://github.com/'+full+'.git'
    if 'origin' not in remotes:git('remote','add','origin',url)
    elif git('remote','get-url','origin')!=url:raise RuntimeError('Origin mismatch; refusing to change it')
    git('push','-u','origin','HEAD:refs/heads/main')
    print(json.dumps({'repository':full,'private':True,'commit':git('rev-parse','HEAD'),'url':repo['html_url']}))

def dispatch(api,mode):
    data=state();full=data['full_name'];nonce=uuid.uuid4().hex[:12]
    api.request('/repos/'+full+'/actions/workflows/build-oaf.yml/dispatches','POST',
                {'ref':'main','inputs':{'mode':mode,'cache':True,'jobs':'2','request_id':nonce}})
    for attempt in range(15):
        rows=api.request('/repos/'+full+'/actions/workflows/build-oaf.yml/runs?event=workflow_dispatch&per_page=30')['workflow_runs']
        matches=[r for r in rows if r.get('display_title','').endswith(nonce)]
        if matches:
            r=matches[0];(STATE.parent/'last-run.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
            print(json.dumps({'run_id':r['id'],'url':r['html_url'],'status':r['status'],'request_id':nonce}));return
        time.sleep(2)
    raise RuntimeError('Dispatch accepted; run ID not yet visible. Check the Actions page before retrying. Request '+nonce)

def watch(api,run_id):
    full=state()['full_name'];last=None
    while True:
        r=api.request(f'/repos/{full}/actions/runs/{run_id}')
        status=(r['status'],r['conclusion'])
        if status!=last:print(json.dumps({'run_id':run_id,'status':r['status'],'conclusion':r['conclusion'],'url':r['html_url']}),flush=True);last=status
        if r['status']=='completed':
            if r['conclusion']!='success':raise RuntimeError('Cloud workflow failed; download diagnostics')
            return
        time.sleep(20)

def download(api,run_id):
    full=state()['full_name'];run=api.request(f'/repos/{full}/actions/runs/{run_id}')
    if run['status']!='completed':raise RuntimeError('Run is not complete')
    dest=ROOT/'工作文件/actions'/str(run_id);dest.mkdir(parents=True,exist_ok=True)
    rows=api.request(f'/repos/{full}/actions/runs/{run_id}/artifacts?per_page=100')['artifacts'];verified=False
    for item in rows:
        name=item['name']
        if item['expired']:continue
        if not (name.startswith('diagnostics-') or name.startswith('S20P-OAF-')):continue
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',name):raise RuntimeError('Unsafe artifact name')
        content=api.request(f"/repos/{full}/actions/artifacts/{item['id']}/zip",binary=True)
        directory=dest/name;directory.mkdir(exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for info in archive.infolist():
                relative=Path(info.filename)
                if relative.is_absolute() or '..' in relative.parts or ':' in info.filename or '\\' in info.filename:raise RuntimeError('Unsafe artifact path')
                if (info.external_attr>>16)&0o170000==0o120000:raise RuntimeError('Artifact symlink rejected')
                if not (directory/relative).resolve().is_relative_to(directory.resolve()):raise RuntimeError('Artifact path escapes destination')
            archive.extractall(directory)
        if name.startswith('S20P-OAF-'):
            if run['conclusion']!='success':raise RuntimeError('Refusing installable label on failed run')
            subprocess.run([__import__('sys').executable,'scripts/download-verified.py',str(directory)],cwd=ROOT,check=True)
            verified=True
        print('Downloaded:',directory)
    if not verified:print('NO INSTALLABLE IPK: diagnostics only')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['status','publish','run','watch','download'])
    parser.add_argument('--name',default='s20p-openappfilter-cloud');parser.add_argument('--mode',choices=['audit','source','sdk','reconstruct'],default='audit');parser.add_argument('--run-id',type=int)
    args=parser.parse_args();api=GitHub()
    if args.action=='status':print('Authenticated GitHub account:',api.request('/user')['login'])
    elif args.action=='publish':publish(api,args.name)
    elif args.action=='run':dispatch(api,args.mode)
    else:
        if not args.run_id:raise RuntimeError('--run-id is required')
        {'watch':watch,'download':download}[args.action](api,args.run_id)

if __name__=='__main__':
    try:main()
    except Exception as e:
        # No credential stdout/stderr, request headers or private key material is printed.
        if isinstance(e,subprocess.CalledProcessError):print('Git or validation command failed; exit code',e.returncode)
        else:print(type(e).__name__+': '+str(e))
        raise SystemExit(1)
