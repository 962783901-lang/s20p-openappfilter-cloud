from common import *
import sys

def main():
    init()
    if len(sys.argv)>1 and sys.argv[1]=='gate':
        require(os.environ.get('MODE')!='reconstruct','Reconstruction runs cannot publish installable packages')
        out=ROOT/'deliverables';marker=out/'COMPATIBLE.json'
        require(marker.is_file(),'No compatibility approval marker')
        obj=json.loads(marker.read_text(encoding='utf-8'))
        require(obj.get('installable') is True,'Delivery did not pass static validation')
        require(obj['sha256sums_sha256']==sha(out/'SHA256SUMS'),'Checksum manifest changed')
        for line in (out/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
            digest,name=line.split('  ',1)
            require(Path(name).name==name and sha(out/name)==digest,'Delivery file changed '+name)
        require(list(out.glob('*.ipk')),'No installable IPK')
        return
    # No raw configs, credentials, work trees, environment variables or unverified IPKs in diagnostic artifacts.
    errors=[]
    for log in sorted(LOGS.glob('*.log')):
        lines=log.read_text(errors='replace').splitlines()
        hits=[(i+1,l) for i,l in enumerate(lines) if re.search(r'error:|Error [0-9]|RuntimeError:|fatal:|FAILED|^E:|No space left',l)]
        if hits:errors.append({'log':log.name,'first_errors':hits[:12]})
    dump(DIAG/'first-errors.json',errors)
    if not (ROOT/'deliverables/COMPATIBLE.json').is_file():
        (DIAG/'BLOCKERS.md').write_text('# 构建未完成\n\n未生成通过兼容性检查的 IPK。请查看 first-errors.json 及对应日志。\n\n'+json.dumps(errors,ensure_ascii=False,indent=2)+'\n')
    dump(DIAG/'run-status.json',{'mode':os.environ.get('MODE','local'),
        'workflow_run':os.environ.get('GITHUB_RUN_ID'),
        'installable_artifact':(ROOT/'deliverables/COMPATIBLE.json').is_file(),
        'errors':errors})

if __name__=='__main__': main()
