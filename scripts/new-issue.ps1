# new-issue.ps1
# NC ticket new-creation script
#
# Usage:
#   .\scripts\new-issue.ps1 "Home screen card spacing fix"
#   .\scripts\new-issue.ps1   (interactive prompt)

param(
    [string]$Title = ""
)

$ErrorActionPreference = "Stop"

# Resolve repo root
if ($PSScriptRoot -and $PSScriptRoot.Length -gt 0) {
    $Root = Split-Path $PSScriptRoot -Parent
} else {
    $Root = (Get-Location).Path
}

$IssuesDir = Join-Path $Root "docs\issues"
$Template  = Join-Path $IssuesDir "NC-TEMPLATE.md"

# Determine next NC number
$numbers = @()
Get-ChildItem $IssuesDir -Filter "NC-*.md" | ForEach-Object {
    if ($_.Name -match "^NC-(\d+)-") {
        $numbers += [int]$Matches[1]
    }
}
if ($numbers.Count -gt 0) {
    $nextNum = ($numbers | Measure-Object -Maximum).Maximum + 1
} else {
    $nextNum = 1
}
$numStr = $nextNum.ToString("000")

# Get title
if ($Title.Length -eq 0) {
    Write-Host "Title for NC-${numStr} (press Enter to finish):" -ForegroundColor Cyan
    $Title = Read-Host
}
if ($Title.Length -eq 0) {
    Write-Error "Title is required."
    exit 1
}

# Build slug (ASCII only; Japanese becomes 'untitled')
$slug = $Title.ToLower()
$slug = [System.Text.RegularExpressions.Regex]::Replace($slug, '[^\w\s-]', '')
$slug = [System.Text.RegularExpressions.Regex]::Replace($slug, '\s+', '-')
$slug = [System.Text.RegularExpressions.Regex]::Replace($slug, '-+', '-')
$slug = $slug.Trim('-')
if ($slug.Length -gt 50) {
    $slug = $slug.Substring(0, 50).TrimEnd('-')
}
if ($slug.Length -eq 0) {
    $slug = "untitled"
}

$fileName = "NC-${numStr}-${slug}.md"
$filePath = Join-Path $IssuesDir $fileName
$today    = (Get-Date).ToString("yyyy-MM-dd")

# Read template and fill in values
$raw = [System.IO.File]::ReadAllText($Template, [System.Text.Encoding]::UTF8)
$raw = $raw.Replace("NC-XXX — [タイトル]", "NC-${numStr} — ${Title}")
$raw = $raw.Replace("YYYY-MM-DD", $today)
$raw = $raw.Replace("[ここに気になった点を書く]", "")
[System.IO.File]::WriteAllText($filePath, $raw, [System.Text.Encoding]::UTF8)

# Append to index.md
$indexPath = Join-Path $IssuesDir "index.md"
$indexRaw  = [System.IO.File]::ReadAllText($indexPath, [System.Text.Encoding]::UTF8)
$entry     = "${nextNum}. **NC-${numStr}** ${Title} - IDEA`n"
$indexRaw  = $indexRaw.TrimEnd() + "`n" + $entry
[System.IO.File]::WriteAllText($indexPath, $indexRaw, [System.Text.Encoding]::UTF8)

# Done
Write-Host ""
Write-Host "  Created: NC-${numStr}" -ForegroundColor Green
Write-Host "  File   : ${filePath}" -ForegroundColor White
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor DarkGray
Write-Host "  1. Open the file and write your observation in IDEA memo" -ForegroundColor DarkGray
Write-Host "  2. Later: ask Claude to expand NC-${numStr} to SPEC" -ForegroundColor DarkGray
Write-Host ""

# Open in VS Code if available
if (Get-Command code -ErrorAction SilentlyContinue) {
    code $filePath
}
