#!/bin/bash
# Script to generate self-signed certs for development

mkdir -p certs
openssl req -new -newkey rsa:2048 -days 365 -nodes -x509 \
    -subj "/C=US/ST=Development/L=Local/O=DevOrg/CN=localhost" \
    -keyout certs/server.key -out certs/server.crt

echo "Generated server.key and server.crt in $(pwd)"
echo "Remember to configure your server to use these files."
echo "These files are .gitignored and should NOT be committed."
