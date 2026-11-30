from common import *
from prepare import validate_lock
import sys
init()
errors=[]
try:validate_lock('source')
except RuntimeError as e:errors.append(str(e))
for key in ['runtime_vermagic','installed_packages','runtime_libraries','runtime_modules']:
    if not TARGET.get(key):errors.append('Missing target.'+key)
report={'status':'BLOCKED' if errors else 'READY_FOR_CLOUD_ATTEMPT','errors':errors,
        'note':'Readiness is not a compilation result or installability approval.'}
dump(DIAG/'readiness.json',report)
print(json.dumps(report,indent=2,ensure_ascii=False))
if errors:sys.exit(2)
