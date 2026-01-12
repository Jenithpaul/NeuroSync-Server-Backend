# NeuroSync Server Backend

A completely self-starting, Dockerized MRI processing server backend.

## Structure
- **api/**: FastAPI control plane.
- **orchestration/**: Event-driven job dispatcher using Redis.
- **workers/**: CPU/GPU workers that spawn ephemeral containers.
- **modules/**: Isolated compute units (like MRI extraction).
- **infra/**: Docker Compose and configuration.
- **bootstrap/**: self-check and initialization scripts.

## Startup Sequence
1. **Entrypoint** (`bootstrap/entrypoint.py`) is the master script.
2. Checks environment (Python, Docker, Compose).
3. Verifies storage paths (Datasets, Assets).
4. Builds required Docker images (Service images + Compute modules).
5. Initializes Database connections.
6. Launches `docker-compose up` to start API, Redis, Postgres, and Workers.

## Job Lifecycle
1. **Creation**: API receives request -> creates Job in DB -> Publishes `JOB_CREATED`.
2. **Dispatch**: Ordinator hears event -> Checks `job_state_machine` -> Determines next stage (e.g., `MRI_EXTRACTION`) -> Pushes to Redis Queue.
3. **Execution**: specific Worker (CPU/GPU) picks up task -> Pulls `neurosync/mri_extraction` image -> Spawns **ephemeral container**.
4. **Completion**: Container runs `run.py` -> exits with 0 -> Worker publishes `STAGE_COMPLETED`.
5. **Next Stage**: Orchestrator hears completion -> Schedules next stage or marks Job COMPLETED.

## Container Lifecycle
- **Services** (API, DB, Redis, Workers): Long-running. Restart on failure.
- **Compute** (MRI Extraction): Ephemeral. Created per job/stage. Destroyed immediately after Use.

## Usage
Run with:
```bash
./scripts/start_server.sh
```

Ensure a `.env` file is present (see `.env.example`).
Ensure dataset paths are correctly mounted or configured in `config/constants.py` or `.env`.
