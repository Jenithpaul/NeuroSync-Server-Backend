# NeuroSync Backend Deployment Guide

This guide describes how to deploy the NeuroSync Backend to a cloud VM (e.g., AWS, Azure, DigitalOcean) with limited resources (2 Cores, 8GB RAM).

## Prerequisites

1.  **Cloud VM**: Ubuntu 22.04 LTS (Recommended)
    *   Minimum: 2 vCPUs, 8GB RAM, 20GB Disk
2.  **Docker & Docker Compose**: Installed on the VM.
3.  **Git**: Installed on the VM.

## Step 1: Prepare the VM

SSH into your VM and update:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install docker.io docker-compose-plugin git -y
```

**Crucial Step for 8GB RAM:** Enable Swap Memory
Processing MRI scans is memory intensive. 8GB might be tight. Add 4GB swap:
```bash
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## Step 2: Deploy Code

Clone the repository:
```bash
git clone https://github.com/Jenithpaul/NeuroSync-Server-Backend.git
cd NeuroSync-Server-Backend/server_backend
```

## Step 3: Configure Environment

Copy the example environment file:
```bash
cp .env.example .env
# OR just edit .env directly
nano .env
```

**Important Changes in `.env`:**
*   Set `POSTGRES_HOST=postgres`
*   Set `REDIS_HOST=redis`
*   Set `MINIO_HOST=minio`

## Step 4: Run with Docker Compose

Start the services:
```bash
cd infra
docker compose up -d --build
```

Check status:
```bash
docker compose ps
```

## Step 5: Optimization for Low Spec VM

If you encounter memory issues:
1.  Limit the `cpu_worker` concurrency (it defaults to 1 per container usually, which is good).
2.  Ensure no other heavy services are running.

## Accessing from Frontend

Your API URL will be: `http://<YOUR_VM_IP>:8000`
Update your Frontend `api_client.py` or configuration to point to this URL instead of `localhost`.
