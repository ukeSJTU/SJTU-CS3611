#!/bin/bash

# Check if port number is provided
if [ -z "$1" ]; then
    echo "Usage: $0 <port_number>"
    exit 1
fi

PORT=$1

# Find process using the port
PID=$(lsof -ti :$PORT)

if [ -z "$PID" ]; then
    echo "No process is using port $PORT"
    exit 0
fi

# Show process details
echo "Process(es) using port $PORT:"
lsof -i :$PORT

# Ask for confirmation
read -p "Do you want to kill the process? (y/N) " answer

# Convert answer to lowercase
answer=${answer,,}

if [[ "$answer" == "y" ]]; then
    kill -9 $PID
    echo "Process killed successfully"
else
    echo "Operation cancelled"
fi
