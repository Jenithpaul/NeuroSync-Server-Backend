import subprocess
import sys
from pathlib import Path

def init_docker():
    print("--- Initializing Docker ---")
    
    # 1. Verify Daemon is running
    try:
        subprocess.run(["docker", "info"], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        print("Error: Docker Daemon is not running.")
        sys.exit(1)

    # 2. Build Images (using docker-compose build)
    # We assume we are in server_backend root or we know partial paths
    # The entrypoint is usually run from server_backend/
    
    compose_file = Path("infra/docker-compose.yml")
    if not compose_file.exists():
        print(f"Error: {compose_file} not found")
        sys.exit(1)

    print("Building services...")
    try:
        subprocess.run(["docker", "compose", "-f", str(compose_file), "build"], check=True)
    except subprocess.CalledProcessError:
        print("Error: Failed to build docker images.")
        sys.exit(1)

    print("Building Compute Modules...")
    try:
        # Build mri_extraction
        subprocess.run([
            "docker", "build", 
            "-t", "neurosync/mri_extraction:latest",
            "-f", "modules/mri_extraction/Dockerfile",
            "modules/mri_extraction"
        ], check=True)
    except subprocess.CalledProcessError:
        print("Error: Failed to build mri_extraction module.")
        sys.exit(1)

    print("Docker initialization complete.")

if __name__ == "__main__":
    init_docker()
