# ═══════════════════════════════════════════════════════
# upload_to_ec2.ps1
# Uploads the funding-bot project from Windows to EC2 via SCP
#
# Usage (from PowerShell):
#   cd D:\funding-bot
#   .\deploy\upload_to_ec2.ps1 -KeyFile "C:\path\to\funding-bot-key.pem" -EC2IP "13.x.x.x"
# ═══════════════════════════════════════════════════════

param(
    [Parameter(Mandatory=$true)]
    [string]$KeyFile,    # Path to your .pem key file

    [Parameter(Mandatory=$true)]
    [string]$EC2IP       # Your EC2 public IP address
)

$LocalProject = "D:\funding-bot"
$RemoteUser   = "ubuntu"
$RemotePath   = "/home/ubuntu/funding-bot"

Write-Host ""
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host "  Uploading funding-bot to EC2" -ForegroundColor Cyan
Write-Host "  Target: $RemoteUser@$EC2IP`:$RemotePath" -ForegroundColor Cyan
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host ""

# Fix pem key permissions (required on Windows for SSH to accept it)
Write-Host "[1/3] Fixing .pem key permissions..." -ForegroundColor Yellow
icacls $KeyFile /inheritance:r /grant:r "${env:USERNAME}:(R)" | Out-Null

# Create remote directory
Write-Host "[2/3] Creating remote directory on EC2..." -ForegroundColor Yellow
ssh -i $KeyFile -o StrictHostKeyChecking=no "$RemoteUser@$EC2IP" "mkdir -p $RemotePath"

# Upload all project files (excluding venv, __pycache__, .git, *.db)
Write-Host "[3/3] Uploading project files (excluding venv, db, cache)..." -ForegroundColor Yellow
scp -i $KeyFile -o StrictHostKeyChecking=no -r `
    "$LocalProject\bot.py" `
    "$LocalProject\config.py" `
    "$LocalProject\database.py" `
    "$LocalProject\scraper.py" `
    "$LocalProject\extractor.py" `
    "$LocalProject\sec_edgar.py" `
    "$LocalProject\requirements.txt" `
    "$LocalProject\deploy" `
    "$RemoteUser@$EC2IP`:$RemotePath/"

Write-Host ""
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
Write-Host "  Upload complete!" -ForegroundColor Green
Write-Host ""
Write-Host "  Next — SSH into your server and run:" -ForegroundColor White
Write-Host "  ssh -i $KeyFile ubuntu@$EC2IP" -ForegroundColor Yellow
Write-Host "  bash ~/funding-bot/deploy/server_setup.sh" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
