FROM python:3.10-slim

WORKDIR /app

# Requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config /app/config
COPY orchestration /app/orchestration

ENV PYTHONPATH=/app

CMD ["python", "orchestration/event_handlers.py"]
