"""Persist notification intent and recheck consent before each email delivery."""
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .db import DirectMessage, Friendship, NotificationEmail, Project, SessionLocal, User, UserSettings, sandbox_engine
from .event_reminders import reminder_key, reminder_recipients, upcoming_start
from .mail_transport import configured_transport
from .notification_email_verification import verified_address_filter, verified_email
from .settings import Settings, account_settings


logger = logging.getLogger(__name__)
RETRY_DELAYS = (60, 300, 1800, 3600)
LEASE_SECONDS = 180


def enqueue(db, *, key, recipient_id, kind, source_id, current, expires):
    insert = sqlite_insert if db.bind.dialect.name == 'sqlite' else pg_insert
    statement = insert(NotificationEmail).values(
        id=key, recipient_id=recipient_id, kind=kind, source_id=source_id,
        state='queued', attempts=0, next_attempt_at=int(current.timestamp()), expires_at=int(expires.timestamp()),
    ).on_conflict_do_nothing(index_elements=[NotificationEmail.id])
    db.execute(statement)


def enqueue_message(db, message):
    if sandbox_engine.get() is not None or configured_transport() is None:
        return
    if not verified_email(db, message.recipient_id) or not account_settings(db, message.recipient_id).message_alerts_email:
        return
    current = datetime.fromisoformat(message.created_at)
    key = hashlib.sha256(f'direct-message:{message.id}'.encode()).hexdigest()
    enqueue(db, key=key, recipient_id=message.recipient_id, kind='direct-message', source_id=message.id,
            current=current, expires=current+timedelta(days=1))


def queue_upcoming_events(db, current):
    # Event strings can include any offset. Bound the scan by calendar date and confirm each instant in UTC.
    start_column = Project.state['starts_at'].as_string()
    earliest = (current-timedelta(days=1)).date().isoformat()
    latest = (current+timedelta(days=3)).date().isoformat()
    projects = db.scalars(select(Project).where(start_column>=earliest,start_column<latest).execution_options(yield_per=100))
    for project in projects:
        start = upcoming_start(project.state,current)
        if start is None:
            continue
        recipients = db.execute(select(UserSettings.user_id,UserSettings.preferences).join(
            User, User.id==UserSettings.user_id,
        ).where(UserSettings.user_id.in_(reminder_recipients(project)),verified_address_filter()))
        for recipient, values in recipients:
            if Settings.model_validate(values).event_reminders_email:
                enqueue(db, key=reminder_key(project.id,recipient,start), recipient_id=recipient,
                        kind='event-reminder', source_id=project.id, current=current, expires=start)


def delivery_content(db, job, current):
    if job.expires_at <= int(current.timestamp()) or not verified_email(db, job.recipient_id):
        return None
    settings = account_settings(db,job.recipient_id)
    user = db.get(User,job.recipient_id)
    if not user:
        return None
    if job.kind == 'event-reminder' and settings.event_reminders_email:
        project = db.get(Project,job.source_id)
        start = upcoming_start(project.state,current) if project else None
        if (start is not None and job.recipient_id in reminder_recipients(project)
                and job.id == reminder_key(project.id,job.recipient_id,start)):
            time = start.astimezone(ZoneInfo(project.state['timezone'])).strftime('%A, %b %d at %I:%M %p %Z')
            return user.email, 'Your LocalHands event is coming up', f'An event you’re hosting or attending starts {time}. Open LocalHands for details from the host.'
    if job.kind == 'direct-message' and settings.message_alerts_email:
        message = db.get(DirectMessage,job.source_id)
        if message and message.recipient_id == user.id and not message.read_at:
            friendship = db.get(Friendship,tuple(sorted((message.sender_id,user.id))))
            if friendship and friendship.status == 'accepted' and not friendship.blocked_by:
                return user.email, 'New message on LocalHands', 'You have a new direct message. Open your Inbox to read and reply.'
    return None


def deliver_one(job_id, transport, current):
    stamp = int(current.timestamp())
    claim = uuid4().hex
    with SessionLocal() as db:
        claimed = db.execute(update(NotificationEmail).where(
            NotificationEmail.id==job_id, NotificationEmail.state=='queued', NotificationEmail.next_attempt_at<=stamp,
        ).values(claim_token=claim,next_attempt_at=stamp+LEASE_SECONDS).returning(NotificationEmail)).scalar_one_or_none()
        if claimed is None:
            return
        db.commit()
        content = delivery_content(db,claimed,current)
    state, next_attempt = 'skipped', stamp
    attempts = claimed.attempts
    if content:
        attempts += 1
        try:
            transport.send(job_id,*content)
            state = 'sent'
        except (OSError,ValueError) as error:
            # SMTP response strings can contain addresses or provider data.
            logger.warning('Notification delivery %s failed (%s, attempt %d)', job_id,type(error).__name__,attempts)
            state = 'failed'
            if attempts<=len(RETRY_DELAYS):
                next_attempt = stamp+RETRY_DELAYS[attempts-1]
                if next_attempt<claimed.expires_at:
                    state = 'queued'
    with SessionLocal() as db:
        db.execute(update(NotificationEmail).where(NotificationEmail.id==job_id,NotificationEmail.claim_token==claim).values(
            state=state,attempts=attempts,next_attempt_at=next_attempt,claim_token=None,
        ))
        db.commit()


def run_cycle(transport, *, current=None):
    clock = (lambda: current) if current is not None else (lambda: datetime.now(timezone.utc))
    now = clock()
    with SessionLocal() as db:
        queue_upcoming_events(db,now)
        db.execute(delete(NotificationEmail).where(NotificationEmail.expires_at<int((now-timedelta(days=30)).timestamp())))
        db.commit()
        due = db.scalars(select(NotificationEmail.id).where(
            NotificationEmail.state=='queued',NotificationEmail.next_attempt_at<=int(now.timestamp()),
        ).order_by(NotificationEmail.next_attempt_at,NotificationEmail.id).limit(50)).all()
    for job_id in due:
        deliver_one(job_id,transport,clock())
