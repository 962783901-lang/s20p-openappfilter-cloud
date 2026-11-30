param(
    [ValidateSet('Login','Status','Publish','Run','Watch','Download')][string]$Action='Status',
    [ValidateSet('audit','source','sdk')][string]$Mode='audit',
    [string]$RepositoryName='s20p-openappfilter-cloud',
    [long]$RunId=0
)
$ErrorActionPreference='Stop'
$ProjectRoot=Split-Path $PSScriptRoot -Parent
Push-Location -LiteralPath $ProjectRoot
try {
    if ($Action -eq 'Login') {
        & git credential-manager github login --device --no-ui
        if ($LASTEXITCODE -ne 0) { throw 'GitHub device login did not complete' }
    } else {
        $TaskArguments=@('scripts/github_api.py',$Action.ToLower(),'--name',$RepositoryName,'--mode',$Mode)
        if ($RunId -gt 0) { $TaskArguments+=@('--run-id',"$RunId") }
        & python @TaskArguments
        if ($LASTEXITCODE -ne 0) { throw 'GitHub operation failed; see preceding status' }
    }
} finally { Pop-Location }
