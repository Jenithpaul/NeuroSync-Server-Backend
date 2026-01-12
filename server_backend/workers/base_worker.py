import redis
import json
import time

class BaseWorker:
    def __init__(self, redis_host, redis_port, queue_name):
        self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
        self.queue_name = queue_name
        self.should_stop = False

    def run(self):
        print(f"Worker listening on {self.queue_name}")
        while not self.should_stop:
            # BLPOP
            item = self.redis.blpop(self.queue_name, timeout=5)
            if item:
                queue, data = item
                try:
                    task = json.loads(data)
                    self.process_task(task)
                except Exception as e:
                    print(f"Error processing task: {e}")

    def process_task(self, task):
        raise NotImplementedError("Subclasses must implement process_task")
