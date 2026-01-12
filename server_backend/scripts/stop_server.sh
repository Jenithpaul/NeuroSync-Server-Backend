#!/bin/bash
cd "$(dirname "$0")/.."
echo "Stopping NeuroSync Server..."
docker compose -f infra/docker-compose.yml down
echo "Stopped."
