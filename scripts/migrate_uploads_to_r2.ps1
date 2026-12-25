<#
.SYNOPSIS
    Uploads static media from C:\Users\veysi\Desktop\backend\uploads (~2.88 GB) to Cloudflare R2 ($0 egress).
.DESCRIPTION
    Supports either `rclone` (recommended for 27,000+ small files) or AWS CLI v2 (`aws s3 sync`).
    Skips duplicate `quran-tefsir/` (~254 MB) if `tefsir/` is already included (override with -IncludeQuranTefsir).
.EXAMPLE
    $env:R2_ACCOUNT_ID="<account_id>"
    $env:R2_ACCESS_KEY_ID="<access_key>"
    $env:R2_SECRET_ACCESS_KEY="<secret_key>"
    $env:R2_BUCKET_NAME="fikir-media"
    .\scripts\migrate_uploads_to_r2.ps1
#>
param(
    [string]$UploadsDir = (Join-Path $PSScriptRoot "..\uploads"),
    [string]$Bucket = $env:R2_BUCKET_NAME,
    [string]$AccountId = $env:R2_ACCOUNT_ID,
    [string]$RcloneRemote = "",
    [switch]$IncludeQuranTefsir,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $UploadsDir)) {
    throw "Uploads directory not found: $UploadsDir"
}
if (-not $Bucket) {
    throw "Set R2_BUCKET_NAME env var or pass -Bucket <name>"
}

$folders = @(
    "quran-audio",
    "quran_data",
    "hadith_data",
    "tefsir",
    "lock_screens",
    "esmahusna",
    "quran_text",
    "notife_sounds",
    "content",
    "takvim",
    "tarih"
)
if ($IncludeQuranTefsir) {
    $folders += "quran-tefsir"
}

Write-Host "=== Cloudflare R2 Migration ($UploadsDir -> $Bucket) ===" -ForegroundColor Cyan

if ($RcloneRemote -or (Get-Command rclone -ErrorAction SilentlyContinue)) {
    $remote = if ($RcloneRemote) { $RcloneRemote } else { "r2" }
    Write-Host "Using rclone remote '$remote:$Bucket' (high concurrency for 27k+ files)..." -ForegroundColor Green
    foreach ($dir in $folders) {
        $src = Join-Path $UploadsDir $dir
        if (-not (Test-Path $src)) { continue }
        $argsList = @(
            "sync", $src, "${remote}:${Bucket}/${dir}",
            "--transfers", "16",
            "--checkers", "32",
            "--header-upload", "Cache-Control: public, max-age=31536000, immutable",
            "--progress"
        )
        if ($DryRun) { $argsList += "--dry-run" }
        Write-Host "-> Syncing $dir ..." -ForegroundColor Yellow
        & rclone @argsList
        if ($LASTEXITCODE -ne 0) { throw "rclone failed for $dir" }
    }
}
elseif (Get-Command aws -ErrorAction SilentlyContinue) {
    if (-not $AccountId) { throw "Set R2_ACCOUNT_ID env var or pass -AccountId for AWS CLI S3 sync" }
    $env:AWS_ACCESS_KEY_ID = $env:R2_ACCESS_KEY_ID
    $env:AWS_SECRET_ACCESS_KEY = $env:R2_SECRET_ACCESS_KEY
    $env:AWS_DEFAULT_REGION = "auto"
    $endpoint = "https://${AccountId}.r2.cloudflarestorage.com"
    Write-Host "Using AWS CLI S3 sync -> $endpoint" -ForegroundColor Green
    foreach ($dir in $folders) {
        $src = Join-Path $UploadsDir $dir
        if (-not (Test-Path $src)) { continue }
        $argsList = @(
            "s3", "sync", $src, "s3://${Bucket}/${dir}",
            "--endpoint-url", $endpoint,
            "--cache-control", "public, max-age=31536000, immutable"
        )
        if ($DryRun) { $argsList += "--dry-run" }
        Write-Host "-> Syncing $dir ..." -ForegroundColor Yellow
        & aws @argsList
        if ($LASTEXITCODE -ne 0) { throw "aws s3 sync failed for $dir" }
    }
}
else {
    Write-Host "Neither 'rclone' nor 'aws' CLI is installed." -ForegroundColor Red
    Write-Host "Install rclone fast via: winget install Rclone.Rclone" -ForegroundColor Yellow
    Write-Host "Then run: rclone config (create S3/Cloudflare R2 remote named 'r2') and re-run this script." -ForegroundColor Yellow
    exit 1
}

Write-Host "`nDone! Next steps:" -ForegroundColor Green
Write-Host "1. Enable R2 Public Access (or bind custom domain cdn.fikirogrencitoplulugu.org.tr) on bucket '$Bucket'."
Write-Host "2. Set R2_PUBLIC_BASE_URL=https://cdn.fikirogrencitoplulugu.org.tr in Vercel Environment Variables."
