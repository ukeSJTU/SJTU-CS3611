# Script to generate self-signed certs for development
# PowerShell version

# Set error action preference to stop on errors
$ErrorActionPreference = "Stop"

# Function to check if OpenSSL is available
function Test-OpenSSL {
    try {
        $null = Get-Command openssl -ErrorAction Stop
        return $true
    }
    catch {
        return $false
    }
}

# Check if openssl is installed
if (-not (Test-OpenSSL)) {
    Write-Host "Error: openssl is required but not installed" -ForegroundColor Red
    Write-Host "You can install OpenSSL using:" -ForegroundColor Yellow
    Write-Host "  - Chocolatey: choco install openssl" -ForegroundColor Yellow
    Write-Host "  - Scoop: scoop install openssl" -ForegroundColor Yellow
    Write-Host "  - Or download from: https://slproweb.com/products/Win32OpenSSL.html" -ForegroundColor Yellow
    exit 1
}

# Create certificate directory
if (-not (Test-Path "certs")) {
    New-Item -ItemType Directory -Path "certs" -Force | Out-Null
}

# Check if certificates already exist
if ((Test-Path "certs/server.crt") -or (Test-Path "certs/server.key")) {
    $response = Read-Host "Certificate files already exist. Overwrite? (y/N)"
    if ($response -notmatch "^[Yy]$") {
        Write-Host "Operation cancelled" -ForegroundColor Yellow
        exit 0
    }
}

Write-Host "Generating self-signed certificate..." -ForegroundColor Green

# Generate certificate with SAN extension for better compatibility
try {
    & openssl req -new -newkey rsa:2048 -days 365 -nodes -x509 `
        -subj "/C=US/ST=Development/L=Local/O=DevOrg/CN=localhost" `
        -addext "subjectAltName=DNS:localhost,DNS:127.0.0.1,IP:127.0.0.1" `
        -keyout certs/server.key -out certs/server.crt
    
    if ($LASTEXITCODE -ne 0) {
        throw "OpenSSL command failed with exit code $LASTEXITCODE"
    }
}
catch {
    Write-Host "Error generating certificate: $_" -ForegroundColor Red
    exit 1
}

# Set appropriate file permissions (Windows equivalent)
# Remove inheritance and set specific permissions
try {
    # Set restrictive permissions on private key (owner only)
    $keyPath = "certs/server.key"
    $acl = Get-Acl $keyPath
    $acl.SetAccessRuleProtection($true, $false)  # Disable inheritance
    $accessRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
        [System.Security.Principal.WindowsIdentity]::GetCurrent().Name,
        "FullControl",
        "Allow"
    )
    $acl.SetAccessRule($accessRule)
    Set-Acl -Path $keyPath -AclObject $acl
    
    # Set read permissions on certificate (more permissive)
    $certPath = "certs/server.crt"
    $acl = Get-Acl $certPath
    # Certificate can have default permissions as it's not sensitive
    
}
catch {
    Write-Host "Warning: Could not set file permissions: $_" -ForegroundColor Yellow
}

Write-Host "Certificate generated successfully!" -ForegroundColor Green
Write-Host "Location: $(Get-Location)\certs\" -ForegroundColor Cyan
Write-Host "Private key: server.key" -ForegroundColor Cyan
Write-Host "Certificate: server.crt" -ForegroundColor Cyan
Write-Host ""
Write-Host "Note: These files should NOT be committed to version control" -ForegroundColor Red

# Optional: Display certificate information
Write-Host ""
Write-Host "Certificate Details:" -ForegroundColor Yellow
try {
    & openssl x509 -in certs/server.crt -text -noout | Select-String "Subject:|Not Before:|Not After:|DNS:"
}
catch {
    Write-Host "Could not display certificate details" -ForegroundColor Yellow
}