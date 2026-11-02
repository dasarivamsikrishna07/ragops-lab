# Opens a deck in real PowerPoint and checks it:
#   * opens without repair, slide count
#   * per slide: animation count, speaker-notes length, text that overflows its shape
#   * exports every slide to PNG for visual review
#   powershell -ExecutionPolicy Bypass -File presentation\verify_deck.ps1 <deck.pptx> <pngDir> <report.json>
param([string]$Deck, [string]$PngDir, [string]$Report)
$ErrorActionPreference = "Stop"
$Deck = [System.IO.Path]::GetFullPath($Deck)
New-Item -ItemType Directory -Force $PngDir | Out-Null
$PngDir = (Resolve-Path $PngDir).Path   # PowerPoint resolves relative paths against its own working dir
$app = New-Object -ComObject PowerPoint.Application
$results = @()
try {
  $pres = $app.Presentations.Open($Deck, $true, $false, $false)   # read-only, no window
  foreach ($s in $pres.Slides) {
    $overflow = @()
    foreach ($sh in $s.Shapes) {
      if ($sh.HasTextFrame -and $sh.TextFrame2.HasText) {
        $tf = $sh.TextFrame2
        if ($tf.AutoSize -eq 0) {
          $need = $tf.TextRange.BoundHeight + $tf.MarginTop + $tf.MarginBottom
          if ($need -gt ($sh.Height + 3)) {
            $overflow += ("{0}: needs {1:N0}pt, has {2:N0}pt :: {3}" -f $sh.Name, $need, $sh.Height, $tf.TextRange.Text.Substring(0, [Math]::Min(50, $tf.TextRange.Text.Length)))
          }
        }
      }
    }
    $notes = ""
    try { $notes = $s.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text } catch {}
    $results += [pscustomobject]@{
      slide = $s.SlideIndex; animations = $s.TimeLine.MainSequence.Count; notes_chars = $notes.Length
      transition = $s.SlideShowTransition.EntryEffect; overflow = $overflow
    }
    $s.Export((Join-Path $PngDir ("s{0:D2}.png" -f $s.SlideIndex)), "PNG", 1600, 900)
  }
  "slides: " + $pres.Slides.Count
  $pres.Close()
} finally { if ($app.Presentations.Count -eq 0) { $app.Quit() } }   # never close a PowerPoint the user has open
$results | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 $Report
$results | ForEach-Object { "{0,2}  anim={1,2}  notes={2,4}  overflow={3}" -f $_.slide, $_.animations, $_.notes_chars, ($_.overflow -join " | ") }
