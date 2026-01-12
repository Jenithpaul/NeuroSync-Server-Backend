#!/bin/bash
# Start Server Script

# Ensure we are in the root of server_backend
cd "$(dirname "$0")/.."

echo "Starting NeuroSync Server..."

# Run entrypoint
python3 bootstrap/entrypoint.py
