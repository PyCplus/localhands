"""Verify the existing account address for optional email notifications."""
from hashlib import sha256
from secrets import token_hex
from time import time

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .db import AuthIdentity, NotificationEmailVerification, SessionLocal, User
from .mail_transport import configured_transport


def verified_address_filter():
    managed = select(AuthIdentity.user_id).where(AuthIdentity.user_id==User.id).exists()
    local = select(NotificationEmailVerification.user_id).where(
        NotificationEmailVerification.user_id==User.id, NotificationEmailVerification.email==User.email,
        NotificationEmailVerification.verified_at.is_not(None),
    ).exists()
    return or_(managed,local)


def verified_email(db, user_id):
    return db.scalar(select(User.id).where(User.id==user_id,verified_address_filter())) is not None


class VerificationCode(BaseModel):
    code: str = Field(min_length=16,max_length=32,pattern=r'^[A-Fa-f0-9 -]+$')


def install(app, current, rate):
    @app.post('/v1/settings/email-verification/request')
    def request_code(request: Request):
        with SessionLocal() as db:
            user = current(request,db)
            transport = configured_transport()
            if transport is None or user.email.endswith('@example.invalid'):
                raise HTTPException(503,'Email verification is unavailable.')
            if verified_email(db,user.id):
                raise HTTPException(409,'This account address is already verified.')
            rate(('verification-mail',user.id),4,3600)
            rate(('verification-mail-ip',request.client.host),20,3600)
            stamp = int(time())
            code = token_hex(8).upper()
            values = dict(email=user.email,code_hash=sha256(code.encode()).hexdigest(),sent_at=stamp,
                          expires_at=stamp+900,verified_at=None)
            insert = sqlite_insert if db.bind.dialect.name=='sqlite' else pg_insert
            statement = insert(NotificationEmailVerification).values(user_id=user.id,**values)
            result = db.execute(statement.on_conflict_do_update(
                index_elements=[NotificationEmailVerification.user_id],set_=values,where=or_(
                    NotificationEmailVerification.email!=user.email,
                    and_(NotificationEmailVerification.verified_at.is_(None),NotificationEmailVerification.sent_at<=stamp-60),
                ),
            ))
            if not result.rowcount:
                raise HTTPException(429,'Wait one minute before requesting another code.')
            address = user.email
            db.commit()
        try:
            transport.send_verification(token_hex(16),address,code)
        except (OSError,ValueError):
            raise HTTPException(503,'The verification email could not be sent. Try again in a minute.') from None
        return {'sent':True}

    @app.post('/v1/settings/email-verification/confirm')
    def confirm_code(body: VerificationCode, request: Request):
        with SessionLocal() as db:
            user = current(request,db)
            rate(('verification-code',user.id),12,3600)
            code = body.code.replace(' ','').replace('-','').upper()
            stamp = int(time())
            result = db.execute(update(NotificationEmailVerification).where(
                NotificationEmailVerification.user_id==user.id, NotificationEmailVerification.email==user.email,
                NotificationEmailVerification.code_hash==sha256(code.encode()).hexdigest(),
                NotificationEmailVerification.expires_at>stamp, NotificationEmailVerification.verified_at.is_(None),
            ).values(code_hash=None,verified_at=stamp))
            if not result.rowcount:
                raise HTTPException(422,'This code has expired or is incorrect. Request a new code if needed.')
            db.commit()
            return {'verified':True}
