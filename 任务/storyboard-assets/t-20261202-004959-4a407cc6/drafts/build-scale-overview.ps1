Add-Type -AssemblyName System.Drawing

$taskRoot = Split-Path -Parent $PSScriptRoot
$assetRoot = Join-Path $taskRoot 'results\今天也值得庆祝-视觉素材\assets'
$outPath = Join-Path $assetRoot 'scale\D01-全素材统一比例总览-v005.png'

$canvas = New-Object System.Drawing.Bitmap 3200, 1800
$graphics = [System.Drawing.Graphics]::FromImage($canvas)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
$graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$graphics.Clear([System.Drawing.Color]::FromArgb(244, 246, 249))

$fontTitle = New-Object System.Drawing.Font('Microsoft YaHei', 42, [System.Drawing.FontStyle]::Bold)
$fontHead = New-Object System.Drawing.Font('Microsoft YaHei', 25, [System.Drawing.FontStyle]::Bold)
$fontBody = New-Object System.Drawing.Font('Microsoft YaHei', 19, [System.Drawing.FontStyle]::Regular)
$ink = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(31, 38, 51))
$muted = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(83, 96, 119))
$goldPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(196, 145, 45), 5)
$bluePen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(54, 85, 166), 4)
$thinPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(164, 173, 190), 2)

$graphics.DrawString('《今天也值得庆祝》全素材统一比例总览', $fontTitle, $ink, 70, 15)
$graphics.DrawString('人物为项目制作身高；场景与小道具为用途缩略图，不共用人物厘米刻度', $fontBody, $muted, 72, 102)

$graphics.DrawRectangle($bluePen, 55, 155, 1510, 1535)
$graphics.DrawString('人物相对高度（统一地面线，5 px = 1 cm）', $fontHead, $ink, 90, 178)
$baseline = 1500
$graphics.DrawLine($goldPen, 110, $baseline, 1500, $baseline)
for ($cm = 0; $cm -le 180; $cm += 20) {
  $y = $baseline - ($cm * 5)
  $graphics.DrawLine($thinPen, 105, $y, 1450, $y)
  $graphics.DrawString("$cm cm", $fontBody, $muted, 112, $y - 26)
}

$characters = @(
  @{ File='characters\A01-艾尔妲-三视图-v002.png'; Name='A01 艾尔妲'; Cm=178; SrcX=20; SrcY=35; SrcW=500; SrcH=945; X=180 },
  @{ File='characters\A02-林德薇恩-三视图-v002.png'; Name='A02 林德薇恩'; Cm=164; SrcX=40; SrcY=18; SrcW=470; SrcH=967; X=650 },
  @{ File='characters\A03-德蕾琪娜-三视图-v002.png'; Name='A03 德蕾琪娜'; Cm=145; SrcX=70; SrcY=65; SrcW=440; SrcH=925; X=1080 }
)
foreach ($c in $characters) {
  $img = [System.Drawing.Image]::FromFile((Join-Path $assetRoot $c.File))
  $h = $c.Cm * 5
  $w = [int]($c.SrcW * $h / $c.SrcH)
  $dest = New-Object System.Drawing.Rectangle($c.X, ($baseline - $h), $w, $h)
  $src = New-Object System.Drawing.Rectangle($c.SrcX, $c.SrcY, $c.SrcW, $c.SrcH)
  $graphics.DrawImage($img, $dest, $src, [System.Drawing.GraphicsUnit]::Pixel)
  $graphics.DrawString("$($c.Name)  $($c.Cm) cm*", $fontBody, $ink, $c.X, 1520)
  $img.Dispose()
}
$graphics.DrawString('*项目制作值，非官方身高', $fontBody, $muted, 90, 1630)

$graphics.DrawRectangle($bluePen, 1605, 155, 1540, 1535)
$graphics.DrawString('场景选用图（同一公寓）', $fontHead, $ink, 1640, 178)
$sceneFiles = @(
  @{File='scenes\B01-玄关与客厅-v004.png';Name='B01 黄昏玄关与客厅';X=1640;Y=230},
  @{File='scenes\B02-开放式厨房-v006.png';Name='B02 开放式厨房';X=2390;Y=230},
  @{File='scenes\B03-餐桌-v006.png';Name='B03 夜间餐桌';X=2015;Y=690}
)
foreach ($s in $sceneFiles) {
  $img = [System.Drawing.Image]::FromFile((Join-Path $assetRoot $s.File))
  $graphics.DrawImage($img, $s.X, $s.Y, 700, 395)
  $graphics.DrawString($s.Name, $fontBody, $ink, $s.X, ($s.Y + 405))
  $img.Dispose()
}

$graphics.DrawString('透明底关键道具表（工程缩略）', $fontHead, $ink, 1640, 1140)
$propFiles = @(
  @{File='props\C01-空白金色纸带-三状态-v002.png';Name='C01 纸带三状态';X=1640;Y=1200},
  @{File='props\C02-工作终端-四视图-v003.png';Name='C02 终端四视图';X=2015;Y=1200},
  @{File='props\C03-厨房动作道具组-v003.png';Name='C03 厨房道具';X=2390;Y=1200},
  @{File='props\C04-餐桌道具组-v003.png';Name='C04 餐桌道具';X=2765;Y=1200}
)
foreach ($p in $propFiles) {
  $img = [System.Drawing.Image]::FromFile((Join-Path $assetRoot $p.File))
  $graphics.DrawImage($img, $p.X, $p.Y, 330, 220)
  $graphics.DrawString($p.Name, $fontBody, $ink, $p.X, 1430)
  $img.Dispose()
}
$graphics.DrawString('正式生成图请按清单打开原件；本页不替代角色三视图、场景原图或透明道具表。', $fontBody, $muted, 1640, 1535)
$graphics.DrawString('官方身份锚点：挽昼角色页与代理人档案；公寓/生活道具：本剧原创罗斯凯利法风格。', $fontBody, $muted, 1640, 1580)

$canvas.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose()
$canvas.Dispose()
$fontTitle.Dispose(); $fontHead.Dispose(); $fontBody.Dispose()
$ink.Dispose(); $muted.Dispose(); $goldPen.Dispose(); $bluePen.Dispose(); $thinPen.Dispose()
Write-Output $outPath
