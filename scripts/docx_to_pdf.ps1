# Converts a .docx to .pdf with Microsoft Word (updates fields such as page numbers first).
# Usage: powershell -File scripts/docx_to_pdf.ps1 docs/report.docx
param([Parameter(Mandatory = $true)][string]$Docx)
$in = (Resolve-Path $Docx).Path
$out = [System.IO.Path]::ChangeExtension($in, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($in, $false, $true)
    $doc.Fields.Update() | Out-Null
    $doc.ExportAsFixedFormat($out, 17)   # 17 = wdExportFormatPDF
    "pages: " + $doc.ComputeStatistics(2)
    $doc.Close($false)
    "saved $out"
} finally {
    $word.Quit()
}
