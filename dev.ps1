# dev.ps1  -  Network Compass ローカル開発環境 起動スクリプト
#
# 使い方:
#   .\dev.ps1          # 通常起動（初回は DB 初期化+シード、2回目以降はそのまま起動）
#   .\dev.ps1 -Reset   # DB を削除してゼロからやり直し（シードも再実行）
#   .\dev.ps1 -Seed    # DB はそのままでシードだけ再実行
#
# 起動後:
#   Frontend : http://localhost:3000
#   API      : http://localhost:8000
#   Swagger  : http://localhost:8000/docs

param(
    [switch]$Reset,
    [switch]$Seed
)

$ErrorActionPreference = "Stop"

$Root         = $PSScriptRoot
$ApiDir       = Join-Path $Root "services\api"
$WebDir       = Join-Path $Root "apps\web"
$SyntheticDir = Join-Path $Root "tools\synthetic-data"
$DbFile       = Join-Path $ApiDir "network_compass_dev.db"
$DbUrl        = "sqlite+pysqlite:///network_compass_dev.db"
$InitScript   = Join-Path $Root "scripts\dev_db_init.py"

function Write-Step([string]$n, [string]$msg) {
    Write-Host "`n[$n] $msg" -ForegroundColor Cyan
}
function Write-Ok([string]$msg) {
    Write-Host "    OK  $msg" -ForegroundColor Green
}
function Write-Warn([string]$msg) {
    Write-Host "    !!  $msg" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Magenta
Write-Host "  Network Compass  -  Dev 起動" -ForegroundColor Magenta
Write-Host "==========================================" -ForegroundColor Magenta

# ─── 0. 前提チェック ────────────────────────────────────────────────
Write-Step "0" "前提ツールを確認..."

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "uv が見つかりません。https://docs.astral.sh/uv/ からインストールしてください。"
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Error "Node.js が見つかりません。https://nodejs.org/ からインストールしてください。"
}

# ポート競合チェック
foreach ($port in @(8000, 3000)) {
    $inUse = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($inUse) {
        Write-Warn "ポート $port が既に使用中です。既存プロセスを終了するか別のターミナルで確認してください。"
    }
}
Write-Ok "uv, node OK"

# ─── 1. DB リセット ─────────────────────────────────────────────────
if ($Reset -and (Test-Path $DbFile)) {
    Write-Step "1" "DB をリセット..."
    Remove-Item $DbFile -Force
    Write-Ok "network_compass_dev.db を削除しました"
} elseif ($Reset) {
    Write-Step "1" "DB リセット (DB ファイルなし、スキップ)"
} else {
    Write-Step "1" "DB リセットなし"
}

# ─── 2. Python 依存パッケージ ────────────────────────────────────────
Write-Step "2" "Python 依存パッケージを同期..."
Push-Location $ApiDir
try {
    uv sync --quiet
} finally {
    Pop-Location
}
Write-Ok "Python パッケージ OK"

# ─── 3. DB テーブル作成（冪等） ──────────────────────────────────────
Write-Step "3" "DB テーブルを作成..."
$dbWasNew = -not (Test-Path $DbFile)
$env:DATABASE_URL = $DbUrl
$env:PYTHONPATH   = "$ApiDir;$SyntheticDir"
Push-Location $ApiDir
try {
    uv run python $InitScript
} finally {
    Pop-Location
}
Write-Ok "テーブル OK"

# ─── 4. デモデータ投入 ──────────────────────────────────────────────
$needSeed = $Reset -or $Seed -or $dbWasNew
if ($needSeed) {
    Write-Step "4" "デモデータを投入..."
    $env:DATABASE_URL = $DbUrl
    $env:PYTHONPATH   = "$ApiDir;$SyntheticDir"
    Push-Location $ApiDir
    try {
        uv run python -m app.commands.demo_reset
    } finally {
        Pop-Location
    }
    Write-Ok "デモデータ投入完了（250名 + Accenture 40名）"
} else {
    Write-Step "4" "デモデータをスキップ（既存 DB あり）"
    Write-Warn "ゼロからやり直す場合は .\dev.ps1 -Reset を実行"
}

# ─── 5. フロントエンド node_modules チェック ────────────────────────
Write-Step "5" "フロントエンドの依存パッケージを確認..."
if (-not (Test-Path (Join-Path $WebDir "node_modules"))) {
    Write-Warn "node_modules が見つかりません。インストール中（時間がかかる場合があります）..."
    Push-Location $Root
    try {
        npx.cmd --yes pnpm@10 install --frozen-lockfile
    } finally {
        Pop-Location
    }
    Write-Ok "node_modules インストール完了"
} else {
    Write-Ok "node_modules OK"
}

# ─── 6. API サーバーを新規ウィンドウで起動 ─────────────────────────
Write-Step "6" "API サーバーを起動 (port 8000)..."
$apiCmd = @"
`$env:PYTHONPATH   = '$ApiDir;$SyntheticDir'
`$env:DATABASE_URL = '$DbUrl'
Set-Location '$ApiDir'
Write-Host ''
Write-Host '  Network Compass API  (port 8000)' -ForegroundColor Cyan
Write-Host '  Swagger: http://localhost:8000/docs' -ForegroundColor DarkGray
Write-Host ''
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"@
Start-Process powershell -ArgumentList "-NoExit", "-Command", $apiCmd
Write-Ok "API ウィンドウを開きました → http://localhost:8000"

# ─── 7. フロントエンドを新規ウィンドウで起動 ────────────────────────
Write-Step "7" "フロントエンドを起動 (port 3000)..."
$webCmd = @"
# Writes (POST/PUT) are accepted only from the site itself. next dev listens on 0.0.0.0, so the
# browser's localhost has to be allowed (see NETWORK_COMPASS_ALLOWED_ORIGINS in .env.example).
`$env:NETWORK_COMPASS_ALLOWED_ORIGINS = 'http://localhost:3000,http://127.0.0.1:3000'
Set-Location '$WebDir'
Write-Host ''
Write-Host '  Network Compass Frontend  (port 3000)' -ForegroundColor Magenta
Write-Host ''
npx.cmd next dev --hostname 0.0.0.0
"@
Start-Process powershell -ArgumentList "-NoExit", "-Command", $webCmd
Write-Ok "Frontend ウィンドウを開きました → http://localhost:3000"

# ─── 完了 ───────────────────────────────────────────────────────────
Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  起動完了！" -ForegroundColor Green
Write-Host ""
Write-Host "  Frontend : http://localhost:3000" -ForegroundColor White
Write-Host "  API      : http://localhost:8000" -ForegroundColor White
Write-Host "  Swagger  : http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "  API と Frontend のログは別ウィンドウで確認できます" -ForegroundColor DarkGray
Write-Host "  終了するにはそれぞれのウィンドウで Ctrl+C" -ForegroundColor DarkGray
Write-Host "==========================================" -ForegroundColor Green
