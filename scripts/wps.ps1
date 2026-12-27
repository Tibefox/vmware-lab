# Run via powershell.exe -NoProfile -STA -File. Only writes into a new directory.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Source,[Parameter(Mandatory)][string]$OutDir,
      [ValidateSet('doc','docx','pdf')][string]$Format='pdf')
$ErrorActionPreference='Stop'
$env:PSModulePath=(Join-Path $PSHOME "Modules")+";"+$env:PSModulePath
$src=Get-Item -LiteralPath $Source
if($src.Extension -notin '.doc','.docx'){throw 'Expected a .doc or .docx file'}
if(Test-Path -LiteralPath $OutDir){throw 'Choose a fresh work directory'}
$out=(New-Item -ItemType Directory -Path $OutDir).FullName
$copy=Join-Path $out ('input'+$src.Extension)
$fs=[IO.File]::Open($src.FullName,'Open','Read','ReadWrite')
try{
  $hash=(Get-FileHash -InputStream $fs).Hash
  $fs.Position=0
  $target=[IO.File]::Open($copy,'CreateNew','Write')
  try{$fs.CopyTo($target)}finally{$target.Dispose()}
}finally{$fs.Dispose()}
if((Get-FileHash -LiteralPath $copy).Hash -ne $hash){throw 'Source changed during copy'}
$app=New-Object -ComObject KWPS.Application
if($app.Documents.Count -gt 0 -or $app.Visible){throw 'No isolated WPS instance. Leave user windows untouched.'}
$doc=$null
try{
  $app.DisplayAlerts=0
  $app.AutomationSecurity=3
  $doc=$app.Documents.Open($copy,$false,$true)
  if($Format -ne 'pdf'){
    $file=Join-Path $out ("report."+$Format)
    $fmt=if($Format -eq 'doc'){0}else{12}
    $doc.SaveAs([string]$file,[int]$fmt)
    $doc.Close(0)
    $doc=$null
    $doc=$app.Documents.Open($file,$false,$true)
  }
  $pdf=Join-Path $out 'review.pdf'
  $doc.ExportAsFixedFormat($pdf,17)
  [IO.File]::WriteAllText((Join-Path $out 'review.txt'),[string]$doc.Content.Text)
  [pscustomobject]@{SourceSHA256=$hash;Pictures=$doc.InlineShapes.Count;PDF=$pdf;Output=$file}
}finally{
  if($null -ne $doc){$doc.Close(0)}
  if($app.Documents.Count -eq 0){$app.Quit()}
}
