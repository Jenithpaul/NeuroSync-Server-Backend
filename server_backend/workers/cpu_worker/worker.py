import os
import docker
import json
from workers.base_worker import BaseWorker
from config.constants import JOB_QUEUE_PREFIX, JOB_EVENTS_CHANNEL

class CPUWorker(BaseWorker):
    def __init__(self):
        super().__init__(
            redis_host=os.getenv("REDIS_HOST", "redis"),
            redis_port=int(os.getenv("REDIS_PORT", 6379)),
            queue_name=f"{JOB_QUEUE_PREFIX}:MRI_EXTRACTION" # Listening for this specific stage for now
        )
        self.docker_client = docker.from_env()

    def process_task(self, task):
        job_id = task.get("job_id")
        stage = task.get("stage")
        print(f"Processing Job {job_id}, Stage {stage} on CPU")

        # Launch ephemeral container
        # We assume dataset paths are known or passed
        # In a real app we'd map job_id -> file path from DB or payload
        # For valid demo, we run the mri_extraction image
        
        try:
            container = self.docker_client.containers.run(
                image="neurosync/mri_extraction:latest", # Built by init_docker
                command=["python", "run.py", "--job-id", job_id],
                detach=True,
                # Mounts need to be absolute HOST paths if running DIND or sibling
                # We assume we have mapped /data in this worker to host /data, 
                # but sibling containers need host paths.
                # Complex in dev, but standard in prod.
                environment={"JOB_ID": job_id}
            )
            
            exit_code = container.wait()["StatusCode"]
            logs = container.logs()
            container.remove()

            if exit_code == 0:
                self.redis.publish(JOB_EVENTS_CHANNEL, json.dumps({
                    "type": "STAGE_COMPLETED",
                    "job_id": job_id,
                    "stage": stage,
                    "payload": task.get("data")
                }))
            else:
                print(f"Container failed: {logs}")
                self.redis.publish(JOB_EVENTS_CHANNEL, json.dumps({
                    "type": "STAGE_FAILED",
                    "job_id": job_id,
                    "stage": stage,
                    "error": "Non-zero exit code"
                }))

        except Exception as e:
            print(f"Docker launch failed: {e}")
            self.redis.publish(JOB_EVENTS_CHANNEL, json.dumps({
                "type": "STAGE_FAILED",
                "job_id": job_id,
                "stage": stage,
                "error": str(e)
            }))

if __name__ == "__main__":
    worker = CPUWorker()
    worker.run()
