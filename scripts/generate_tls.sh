#!/bin/bash
# Script to generate self-signed certs for development

set -e # Exit on any error

# Check if openssl is installed
if ! command -v openssl &>/dev/null; then
    echo "Error: openssl is required but not installed"
    exit 1
fi

# Create certificate directory
mkdir -p certs

# Check if certificates already exist
if [[ -f "certs/server.crt" ]] || [[ -f "certs/server.key" ]]; then
    read -p "Certificate files already exist. Overwrite? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Operation cancelled"
        exit 0
    fi
fi

echo "Generating self-signed certificate..."

# Generate certificate with SAN extension for better compatibility
openssl req -new -newkey rsa:2048 -days 365 -nodes -x509 \
    -subj "/C=US/ST=Development/L=Local/O=DevOrg/CN=localhost" \
    -addext "subjectAltName=DNS:localhost,DNS:127.0.0.1,IP:127.0.0.1" \
    -keyout certs/server.key -out certs/server.crt

# Set appropriate file permissions
chmod 600 certs/server.key
chmod 644 certs/server.crt

echo "Certificate generated successfully!"
echo "Location: $(pwd)/certs/"
echo "Private key: server.key"
echo "Certificate: server.crt"
echo ""
echo "Note: These files should NOT be committed to version control"
