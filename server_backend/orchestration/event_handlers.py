import json
import redis
from config.constants import JOB_EVENTS_CHANNEL
from orchestration.dispatcher import Dispatcher
from orchestration.job_state_machine import JobState

def run_event_listener():
    r = redis.Redis(host="redis", port=6379, decode_responses=True)
    pubsub = r.pubsub()
    pubsub.subscribe(JOB_EVENTS_CHANNEL)
    
    dispatcher = Dispatcher(r)
    
    print(f"Listening for events on {JOB_EVENTS_CHANNEL}...")

    for message in pubsub.listen():
        if message["type"] == "message":
            data = json.loads(message["data"])
            event_type = data.get("type")
            job_id = data.get("job_id")
            print(f"Received event: {event_type} for Job {job_id}")
            
            if event_type == "JOB_CREATED":
                # Start the pipeline
                dispatcher.dispatch_next_stage(job_id, current_stage=None, job_data=data.get("payload"))
            
            elif event_type == "STAGE_COMPLETED":
                # Move to next
                current_stage = data.get("stage")
                dispatcher.dispatch_next_stage(job_id, current_stage=current_stage, job_data=data.get("payload"))
            
            elif event_type == "STAGE_FAILED":
                print(f"Job {job_id} failed at {data.get('stage')}")
                # Update DB state to FAILED (omitted)

if __name__ == "__main__":
    run_event_listener()
