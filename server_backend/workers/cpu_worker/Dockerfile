FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config /app/config
COPY workers /app/workers

ENV PYTHONPATH=/app

CMD ["python", "workers/cpu_worker/worker.py"]
