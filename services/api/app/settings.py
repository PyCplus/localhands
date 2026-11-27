"""Account-owned appearance and notification preferences."""
from typing import Literal

from fastapi import Request
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .db import SessionLocal, UserSettings
from .mail_transport import configured_transport
from .notification_email_verification import verified_email


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid')

    theme: Literal['light', 'dark'] = 'light'
    event_reminders_in_app: StrictBool = True
    message_alerts_in_app: StrictBool = True
    event_reminders_email: StrictBool = False
    message_alerts_email: StrictBool = False


def account_settings(db, user_id: str) -> Settings:
    row = db.get(UserSettings, user_id)
    return Settings.model_validate(row.preferences) if row else Settings()


def install(app, current):
    def response(db, user, settings: Settings, *, theme_saved: bool) -> dict:
        available = bool(configured_transport()) and not user.email.endswith('@example.invalid')
        verified = available and verified_email(db, user.id)
        return {**settings.model_dump(), 'theme_saved': theme_saved, 'email_delivery_available': verified,
                'email_verification_available': available and not verified}

    @app.get('/v1/settings')
    def read(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            row = db.get(UserSettings, user.id)
            settings = Settings.model_validate(row.preferences) if row else Settings()
            return response(db, user, settings, theme_saved=row is not None)

    @app.post('/v1/settings')
    def save(body: Settings, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            insert = sqlite_insert if db.bind.dialect.name == 'sqlite' else pg_insert
            statement = insert(UserSettings).values(user_id=user.id, preferences=body.model_dump())
            db.execute(statement.on_conflict_do_update(
                index_elements=[UserSettings.user_id], set_={'preferences': statement.excluded.preferences},
            ))
            db.commit()
            return response(db, user, body, theme_saved=True)
