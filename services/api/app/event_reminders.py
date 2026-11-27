"""Shared eligibility and identity for reminders across delivery channels."""
import uuid
from datetime import datetime, timedelta


REMINDER_WINDOW = timedelta(hours=24)


def upcoming_start(state: dict, current: datetime) -> datetime | None:
    if state['demo'] or not state.get('starts_at') or state.get('help_status') in {'completed','canceled'}:
        return None
    start = datetime.fromisoformat(state['starts_at'])
    return start if current < start <= current + REMINDER_WINDOW else None


def reminder_recipients(project) -> set[str]:
    return {project.owner_id} | {row['user_id'] for row in project.state.get('role_signups', []) if row['status']=='confirmed'}


def reminder_key(project_id: str, user_id: str, start: datetime) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL,f'localhands:reminder:{project_id}:{user_id}:{start.timestamp()}'))
