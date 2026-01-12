FROM python:3.10-slim

WORKDIR /app

# Copy generic requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy necessary code
COPY config /app/config
COPY api /app/api
COPY modules /app/modules
COPY orchestration /app/orchestration
COPY assets /app/assets

ENV PYTHONPATH=/app

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
