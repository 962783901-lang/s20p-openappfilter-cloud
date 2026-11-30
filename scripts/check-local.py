"""Local script validation only; does not cross-compile or use WSL."""
from pathlib import Path
import ast,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
for path in sorted((ROOT/'scripts').glob('*.py'))+sorted((ROOT/'tests').glob('*.py')):
    ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
    print('Python syntax OK:',path.relative_to(ROOT))
for path in (ROOT/'config').glob('*.json'):json.loads(path.read_text(encoding='utf-8'))
import yaml
# BaseLoader keeps YAML 1.1's `on` from being parsed as a boolean.
w=yaml.load((ROOT/'.github/workflows/build-oaf.yml').read_text(encoding='utf-8'),Loader=yaml.BaseLoader)
assert set(w['on'])=={'workflow_dispatch'},'Only manual dispatch is allowed'
assert w['permissions']=={'contents':'read'}
for step in w['jobs']['build']['steps']:
    if 'uses' in step:
        import re
        assert re.search(r'@[0-9a-f]{40}$',step['uses']),'Unpinned Actions dependency'
assert w['jobs']['build']['runs-on']=='ubuntu-24.04'
subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT,check=True)
print('Local checks passed. No cloud compilation or IPK validation was performed.')
