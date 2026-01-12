import subprocess
import sys
import os
from pathlib import Path

def load_env():
    """Manually load .env variables without needing external deps like python-dotenv"""
    env_path = Path(".env")
    if env_path.exists():
        print(f"Loading environment from {env_path.absolute()}")
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    key, _, val = line.partition('=')
                    if key:
                        os.environ[key.strip()] = val.strip()

def entrypoint():
    print("### NeuroSync Server Bootstrap ###")
    load_env()
    
    # 1. Environment
    ret = subprocess.call([sys.executable, "bootstrap/check_environment.py"])
    if ret != 0: sys.exit(ret)

    # 2. Storage
    ret = subprocess.call([sys.executable, "bootstrap/init_storage.py"])
    if ret != 0: sys.exit(ret)

    # 3. Docker Init (Builds)
    ret = subprocess.call([sys.executable, "bootstrap/init_docker.py"])
    if ret != 0: sys.exit(ret)
    
    # 4. DB Init (Placeholder for migrations if running locally)
    ret = subprocess.call([sys.executable, "bootstrap/init_db.py"])
    if ret != 0: sys.exit(ret)

    # 5. Launch
    print("### Starting Docker Compose ###")
    try:
        subprocess.run(["docker", "compose", "-f", "infra/docker-compose.yml", "up", "-d"], check=True)
        print("Server started successfully.")
    except subprocess.CalledProcessError:
        print("Failed to start server.")
        sys.exit(1)

if __name__ == "__main__":
    # Ensure we are in root
    # os.chdir("..") # Assuming called from root? 
    # The user instruction says calls all above.
    entrypoint()
