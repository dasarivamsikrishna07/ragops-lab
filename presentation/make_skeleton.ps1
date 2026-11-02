# Copies the ITR template and duplicates its section-breaker and demo slides with PowerPoint
# itself (pixel-perfect copies, including pictures). The original template is never modified.
#   powershell -ExecutionPolicy Bypass -File presentation\make_skeleton.ps1 <template.pptx> <out.pptx>
param(
  [Parameter(Mandatory = $true)][string]$Template,
  [Parameter(Mandatory = $true)][string]$Out
)
$ErrorActionPreference = "Stop"
$Out = [System.IO.Path]::GetFullPath($Out)
Copy-Item -LiteralPath $Template -Destination $Out -Force
$app = New-Object -ComObject PowerPoint.Application
try {
  $pres = $app.Presentations.Open($Out, $false, $false, $false)
  # Template order: 1 cover, 2 agenda, 3 content, 4 section breaker, 5 demo, 6 Q&A, 7 HQ
  for ($i = 0; $i -lt 4; $i++) { $null = $pres.Slides.Item(4).Duplicate() }   # 5 section breakers (4..8)
  $null = $pres.Slides.Item(9).Duplicate()                                     # 2 demo slides (9, 10)
  $pres.Save()
  "slides: " + $pres.Slides.Count
  $pres.Close()
} finally {
  $app.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
