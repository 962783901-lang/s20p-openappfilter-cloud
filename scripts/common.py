from pathlib import Path
import hashlib, json, os, re, subprocess, urllib.request
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '.work'
LOGS = WORK / 'logs'
DIAG = WORK / 'diagnostics'
TARGET = json.loads((ROOT / 'config/target.json').read_text(encoding='utf-8'))
LOCK = json.loads((ROOT / 'config/build-lock.json').read_text(encoding='utf-8'))

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''): h.update(b)
    return h.hexdigest()

def require(ok, message):
    if not ok: raise RuntimeError(message)

def init():
    for d in (WORK, LOGS, DIAG): d.mkdir(parents=True, exist_ok=True)

def run(args, cwd=None, capture=False):
    if capture:
        return subprocess.check_output(args, cwd=cwd, text=True, stderr=subprocess.STDOUT).strip()
    print('+ ' + ' '.join(map(str, args)), flush=True)
    subprocess.run(args, cwd=cwd, check=True)

def public_url(url):
    from urllib.parse import urlparse
    u = urlparse(url)
    require(u.scheme == 'https' and u.hostname and not u.username and not u.password and not u.query,
            'Only public HTTPS URLs without credentials or query strings are allowed')
    return url

def download(spec, dest):
    public_url(spec['url'])
    require(re.fullmatch(r'[0-9a-f]{64}', spec.get('sha256','')), 'Missing real download SHA256')
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or sha(dest) != spec['sha256']:
        request = urllib.request.Request(spec['url'], headers={'User-Agent':'s20p-oaf-build'})
        with urllib.request.urlopen(request, timeout=120) as src, dest.open('wb') as out:
            import shutil
            shutil.copyfileobj(src, out)
    require(sha(dest) == spec['sha256'], 'Download hash mismatch: ' + dest.name)
    return dest

def checkout(spec, path):
    require(re.fullmatch(r'[0-9a-f]{40}', spec.get('commit','')), 'Full Git commit is required')
    public_url(spec['url'])
    require(not path.exists(), 'Source directory already exists; use a fresh runner')
    run(['git','init',str(path)])
    run(['git','-C',str(path),'remote','add','origin',spec['url']])
    run(['git','-C',str(path),'fetch','--depth=1','origin',spec['commit']])
    run(['git','-C',str(path),'checkout','--detach','FETCH_HEAD'])
    require(run(['git','rev-parse','HEAD'],cwd=path,capture=True) == spec['commit'], 'Commit mismatch')

def config_values(text):
    return dict(re.findall(r'^(CONFIG_[A-Za-z0-9_-]+)=(.*)$', text, re.M))

def normalized_config(text):
    return ''.join(k+'='+v+'\n' for k,v in sorted(config_values(text).items())).encode()

def dump(path, value):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n',encoding='utf-8')
