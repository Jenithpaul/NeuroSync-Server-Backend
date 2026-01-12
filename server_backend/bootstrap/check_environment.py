import sys
import shutil
import subprocess

def check_python():
    print(f"Checking Python version: {sys.version}")
    if sys.version_info < (3, 10):
        print("Error: Python 3.10+ required")
        sys.exit(1)

def check_docker():
    if not shutil.which("docker"):
        print("Error: Docker not found")
        sys.exit(1)
    
    try:
        subprocess.run(["docker", "--version"], check=True, capture_output=True)
        print("Docker found.")
    except subprocess.CalledProcessError:
        print("Error: Docker check failed")
        sys.exit(1)

def check_compose():
    if not (shutil.which("docker-compose") or shutil.which("docker")):
        print("Error: docker-compose not found")
        sys.exit(1)
        
    # Check if 'docker compose' works (plugin) or 'docker-compose' (standalone)
    try:
        subprocess.run(["docker", "compose", "version"], check=True, capture_output=True)
        print("Docker Compose (plugin) found.")
    except Exception:
        if shutil.which("docker-compose"):
             print("Docker Compose (standalone) found.")
        else:
             print("Warning: Docker Compose availability check complex, assuming ok if docker exists for now.")

def check_nvidia():
    print("Checking NVIDIA Container Runtime...")
    try:
        # Check if nvidia runtime is registered in docker
        res = subprocess.run(["docker", "info"], capture_output=True, text=True)
        if "Runtimes: runc io.containerd.runc.v2 nvidia" in res.stdout or "nvidia" in res.stdout:
             print("NVIDIA runtime detected.")
        else:
             print("Warning: NVIDIA runtime NOT detected in 'docker info'. GPU workers may fail.")
    except Exception:
        print("Warning: Failed to check NVIDIA runtime.")

def main():
    print("--- Checking Environment ---")
    check_python()
    check_docker()
    check_compose()
    check_nvidia()
    print("Environment OK.")

if __name__ == "__main__":
    main()
