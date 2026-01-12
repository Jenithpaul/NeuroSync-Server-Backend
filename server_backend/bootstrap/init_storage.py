import os
import sys
from pathlib import Path

def init_storage():
    print("--- Initializing Storage ---")
    
    # Check paths
    # These might be env vars or hardcoded expectations
    
    dataset_path = os.getenv("DATASET_PATH") or os.getenv("NEUROSYNC_DATASET_PATH") or "../neuronotion_outputs"
    assets_path = os.getenv("ASSETS_PATH") or os.getenv("NEUROSYNC_ASSETS_PATH") or "assets"

    if not os.path.exists(dataset_path):
        print(f"Warning: Dataset path {dataset_path} does not exist. (Might be mounted later)")
    
    if not os.path.exists(assets_path):
        print(f"Warning: Assets path {assets_path} does not exist.")

    print("Storage checks passed (with warnings if any).")

if __name__ == "__main__":
    init_storage()
