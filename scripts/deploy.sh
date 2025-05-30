#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Configuration
PROJECT_DIR="/home/ecs-user/Projects/whisper"
BACKUP_DIR="/home/ecs-user/Documents/whisper-bkp"
NGINX_SITE_NAME="whisper"
SERVER_DB_NAME="chat_server.db"

log_info "Starting deployment..."

# Create backup
log_info "Creating backup..."
mkdir -p $BACKUP_DIR
if [ -d "$PROJECT_DIR" ]; then
    cp -r $PROJECT_DIR $BACKUP_DIR/backup-$(date +%Y%m%d-%H%M%S)
fi

# Navigate to project directory
cd $PROJECT_DIR

# Pull latest code
log_info "Pulling latest code..."
git pull origin main

# Step 1: Setup Python virtual environment
log_info "Setting up Python virtual environment..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    log_info "Created new virtual environment"
else
    log_info "Using existing virtual environment"
fi

source .venv/bin/activate
pip install --upgrade pip
# TODO: switch to `pip install .` only after deps are stable
pip install .[dev]

# Step 2: Create config files
cp configs/server.example.toml configs/server.toml
cp configs/client.example.toml configs/client.toml

# Step 2: Database operations
log_info "Setting up database..."
if [ ! -f "$SERVER_DB_NAME" ]; then
    touch $SERVER_DB_NAME
else
    log_info "Database already exists"
fi

# Step 3: Setup Nginx configuration
log_info "Configuring Nginx..."
if [ -f "configs/$NGINX_SITE_NAME.conf" ]; then
    sudo cp configs/$NGINX_SITE_NAME.conf /etc/nginx/conf.d/$NGINX_SITE_NAME.conf
    sudo nginx -t
    sudo systemctl reload nginx

    # Test nginx configuration
    if sudo nginx -t; then
        sudo systemctl reload nginx
        log_info "Nginx configuration updated successfully"
    else
        log_error "Nginx configuration test failed"
        exit 1
    fi
else
    log_warn "No Nginx configuration file found"
fi

log_info "Deployment completed successfully!"
