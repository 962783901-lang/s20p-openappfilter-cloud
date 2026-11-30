"""Apply the scoped OAF template layout fix; does not change kernel or routing."""
from pathlib import Path

MARKER = 'id="oaf-theme-layout-fix"'

def patch_template(path, css):
    path = Path(path)
    data = path.read_text(encoding='utf-8')
    if MARKER in data:
        raise RuntimeError('OAF layout fix already present; inspect before replacing')
    data += '\n<style '+MARKER+'>\n'+css+'\n</style>\n'
    path.write_text(data, encoding='utf-8', newline='\n')

if __name__ == '__main__':
    import sys
    root = Path(__file__).resolve().parents[1]
    patch_template(sys.argv[1], (root/'config/oaf-ui-layout.css').read_text(encoding='utf-8'))
