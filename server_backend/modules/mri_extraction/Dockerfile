FROM python:3.10-slim

WORKDIR /app

# Minimal deps for compute
RUN pip install numpy

COPY . /app

# run.py expects to be in root of /app or similar
# The code above "COPY . /app" assumes we build from modules/mri_extraction directory context or similar.
# If building from root, we need to adjust.
# In init_docker.py, we should build this with context modules/mri_extraction

CMD ["python", "run.py"]
