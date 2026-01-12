import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
BOOTSTRAP_DIR = BASE_DIR / "bootstrap"
# Define assets and dataset paths - typically these are mounted
# In container, we expect specific mount points
DATASET_MOUNT_PATH = Path("/data/datasets")
ASSETS_MOUNT_PATH = Path("/opt/assets")
OUTPUT_MOUNT_PATH = Path("/data/outputs")

# Queue Names
JOB_QUEUE_PREFIX = "job_queue"
# Redis Channels
JOB_EVENTS_CHANNEL = "job_events"

# Job States
class JobStatus:
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

# Pipeline Stages
class PipelineStage:
    MRI_EXTRACTION = "MRI_EXTRACTION"
    SKULL_STRIPPING = "SKULL_STRIPPING"
