import yaml
import redis
import json
from pathlib import Path
from config.constants import JOB_QUEUE_PREFIX

class Dispatcher:
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.pipelines = self.load_pipelines()

    def load_pipelines(self):
        # Load yaml
        path = Path(__file__).parent / "pipelines" / "mri_pipeline.yaml"
        with open(path, "r") as f:
            return yaml.safe_load(f)

    def dispatch_next_stage(self, job_id: str, current_stage: str = None, job_data: dict = None):
        # Logic to determine next stage
        # For simplicity, if current is None, start first stage.
        # If current is X, find next in list.
        
        pipeline = self.pipelines.get("mri_pipeline")
        stages = pipeline.get("stages", [])
        
        next_stage_name = None
        if current_stage is None:
            next_stage_name = stages[0]
        else:
            try:
                idx = stages.index(current_stage)
                if idx + 1 < len(stages):
                    next_stage_name = stages[idx + 1]
            except ValueError:
                pass # Stage not found in pipeline
        
        if next_stage_name:
            print(f"Dispatching Job {job_id} to stage {next_stage_name}")
            # Push to specific queue? Or general queue with type?
            # We used JOB_QUEUE_PREFIX defined in constants
            # Let's say we have queues like "job_queue:MRI_EXTRACTION"
            queue_name = f"{JOB_QUEUE_PREFIX}:{next_stage_name}"
            
            task_payload = {
                "job_id": job_id,
                "stage": next_stage_name,
                "data": job_data
            }
            self.redis.rpush(queue_name, json.dumps(task_payload))
            return next_stage_name
        else:
            print(f"Job {job_id} finished all stages.")
            return None
