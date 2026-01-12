FROM python:3.10-slim
# In reality, use nvidia/cuda base if needed for libraries, but if it just spawns containers, python is fine.
# The spawned container needs the GPU.

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config /app/config
COPY workers /app/workers

ENV PYTHONPATH=/app

CMD ["python", "workers/gpu_worker/worker.py"]
