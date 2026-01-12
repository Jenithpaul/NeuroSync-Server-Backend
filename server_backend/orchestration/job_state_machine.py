# Enforces state transitions
class JobState:
    CREATED = "CREATED"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

VALID_TRANSITIONS = {
    JobState.CREATED: [JobState.QUEUED, JobState.FAILED],
    JobState.QUEUED: [JobState.PROCESSING, JobState.FAILED],
    JobState.PROCESSING: [JobState.COMPLETED, JobState.FAILED],
    JobState.COMPLETED: [], # Terminal
    JobState.FAILED: [JobState.QUEUED] # Retry
}

def can_transition(current: str, next_state: str) -> bool:
    return next_state in VALID_TRANSITIONS.get(current, [])
