from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select

from test_api import account
from test_community import action, create, signup
from test_neighbors import post

from app.db import AuthIdentity, NotificationEmail, NotificationEmailVerification, SessionLocal
from app.mail_transport import configured_transport
from app.notifications import deliver_one, queue_upcoming_events, run_cycle


class MailSink:
    def __init__(self, fail_first=False):
        self.sent = []
        self.verifications = []
        self.fail_first = fail_first

    def send(self, *message):
        if self.fail_first:
            self.fail_first = False
            raise OSError('Temporary test failure')
        self.sent.append(message)

    def send_verification(self, key, address, code):
        self.verifications.append((address,code))


def enable_mail(monkeypatch):
    for name, value in {
        'NOTIFICATION_EMAIL_ENABLED':'1', 'NOTIFICATION_APP_URL':'https://localhands.example/',
        'NOTIFICATION_SMTP_HOST':'smtp.example', 'NOTIFICATION_SMTP_USER':'test',
        'NOTIFICATION_SMTP_PASSWORD':'test', 'NOTIFICATION_SMTP_FROM':'alerts@localhands.example',
    }.items():
        monkeypatch.setenv(name,value)
    assert configured_transport() is not None


def verify_account(user):
    with SessionLocal() as db:
        db.add(AuthIdentity(issuer='fixture',subject=uuid4().hex,user_id=user['id']))
        db.commit()


def queued_for(user_id):
    with SessionLocal() as db:
        return db.scalars(select(NotificationEmail).where(NotificationEmail.recipient_id==user_id)).all()


def test_transport_authenticates_after_tls_and_never_sends_from_the_demo(monkeypatch):
    enable_mail(monkeypatch)
    calls = []

    class SMTP:
        def __init__(self,host,port,timeout):
            calls.append(('connect',host,port,timeout))

        def starttls(self,context):
            calls.append(('encrypt',context.check_hostname))

        def login(self,username,password):
            calls.append(('login',username,password))

        def send_message(self,message):
            calls.append(('send',message['Message-ID'],message.get_content()))

        def close(self):
            calls.append(('close',))

    monkeypatch.setattr('app.mail_transport.smtplib.SMTP',SMTP)
    configured_transport().send('key','volunteer@example.test','Event reminder','Your event starts soon.')
    assert [call[0] for call in calls]==['connect','encrypt','login','send','close']
    assert calls[1]==('encrypt',True)
    assert calls[3][1]=='<key@localhands.example>' and 'https://localhands.example/' in calls[3][2]
    monkeypatch.setenv('LOCALHANDS_HACKATHON_DEMO','1')
    assert configured_transport() is None


def test_direct_message_alerts_retry_and_never_include_the_message(monkeypatch):
    enable_mail(monkeypatch)
    sender, first = account('Sender')
    recipient, second = account('Recipient')
    post(recipient,'/profile',{'public_profile':True})
    post(sender,f"/members/{second['id']}/connection",{'action':'request'})
    post(recipient,f"/members/{first['id']}/connection",{'action':'accept'})

    assert not recipient.get('/v1/settings').json()['email_delivery_available']
    post(recipient,'/settings',{'message_alerts_email':True})
    post(sender,f"/messages/{second['id']}",{'body':'An unverified account gets no alert.'})
    assert queued_for(second['id'])==[]
    confirmation = MailSink()
    monkeypatch.setattr('app.notification_email_verification.configured_transport',lambda: confirmation)
    assert recipient.get('/v1/settings').json()['email_verification_available']
    post(recipient,'/settings/email-verification/request',{})
    address,code = confirmation.verifications[0]
    assert address==second['email']
    post(sender,'/settings/email-verification/confirm',{'code':code},422)
    post(recipient,'/settings/email-verification/confirm',{'code':code})
    assert recipient.get('/v1/settings').json()['email_delivery_available']
    post(sender,f"/messages/{second['id']}",{'body':'Very private message text.'})
    now = datetime.now(timezone.utc)
    sink = MailSink(fail_first=True)
    run_cycle(sink,current=now)
    queued, = queued_for(second['id'])
    assert (queued.state,queued.attempts)==('queued',1)
    run_cycle(sink,current=now+timedelta(seconds=61))
    run_cycle(sink,current=now+timedelta(minutes=2))
    key,address,subject,body = sink.sent[0]
    assert len(sink.sent)==1 and key==queued.id and address==second['email']
    assert subject=='New message on LocalHands' and 'private message text' not in body
    assert queued_for(second['id'])[0].state=='sent'

    post(sender,f"/messages/{second['id']}",{'body':'This will be read before delivery.'})
    post(recipient,f"/messages/{first['id']}/read",{})
    run_cycle(sink,current=now+timedelta(minutes=3))
    assert len(sink.sent)==1
    assert {job.state for job in queued_for(second['id'])}=={'sent','skipped'}


def test_verification_codes_expire_and_cannot_be_replayed_or_stored_in_plaintext(monkeypatch):
    enable_mail(monkeypatch)
    from app import notification_email_verification
    user, identity = account('Member')
    sink = MailSink()
    stamp = int(datetime.now(timezone.utc).timestamp())
    monkeypatch.setattr(notification_email_verification,'configured_transport',lambda: sink)
    monkeypatch.setattr(notification_email_verification,'time',lambda: stamp)
    request = '/settings/email-verification/request'
    confirm = '/settings/email-verification/confirm'
    assert post(user,request,{})=={'sent':True}
    post(user,request,{},429)
    _,first = sink.verifications[0]
    with SessionLocal() as db:
        row = db.get(NotificationEmailVerification,identity['id'])
        assert row.code_hash!=first and len(row.code_hash)==64 and not row.verified_at
    stamp += 900
    post(user,confirm,{'code':first},422)
    post(user,request,{})
    _,second = sink.verifications[1]
    post(user,confirm,{'code':first},422)
    assert post(user,confirm,{'code':second.lower()})=={'verified':True}
    post(user,confirm,{'code':second},422)
    post(user,request,{},409)
    with SessionLocal() as db:
        row = db.get(NotificationEmailVerification,identity['id'])
        assert row.code_hash is None and row.verified_at==stamp
    settings = user.get('/v1/settings').json()
    assert settings['email_delivery_available'] and not settings['message_alerts_email'] and not settings['event_reminders_email']


def test_event_reminders_respect_current_commitments_and_opt_in(monkeypatch):
    enable_mail(monkeypatch)
    host, organizer = account('Organizer')
    volunteer, attendee = account('Volunteer')
    interested, pending = account('Pending')
    now = datetime.now(timezone.utc)
    start = now+timedelta(hours=12)
    project = create(host,starts_at=start.isoformat(),ends_at=(start+timedelta(hours=2)).isoformat())
    confirmed = signup(volunteer,project)
    signup(interested,project)
    assert action(host,project,'confirm_role',{'signup_id':confirmed['id']}).status_code==200
    for client,user in ((host,organizer),(volunteer,attendee),(interested,pending)):
        verify_account(user)
        post(client,'/settings',{'event_reminders_in_app':False,'event_reminders_email':True})
    with SessionLocal() as db:
        queue_upcoming_events(db,now)
        db.commit()
    assert len(queued_for(organizer['id']))==len(queued_for(attendee['id']))==1
    assert not queued_for(pending['id'])
    assert action(volunteer,project,'withdraw_role',{'signup_id':confirmed['id']}).status_code==200
    sink = MailSink()
    run_cycle(sink,current=now)
    run_cycle(sink,current=now+timedelta(minutes=1))
    assert [(job[1],job[2]) for job in sink.sent]==[(organizer['email'],'Your LocalHands event is coming up')]
    assert queued_for(attendee['id'])[0].state=='skipped'
    assert not [m for m in host.get('/v1/inbox').json() if m['kind']=='reminder']


def test_worker_honors_a_live_claim_and_recovers_after_expiry(monkeypatch):
    enable_mail(monkeypatch)
    host, organizer = account('Organizer')
    verify_account(organizer)
    post(host,'/settings',{'event_reminders_email':True})
    now = datetime.now(timezone.utc)
    start = now+timedelta(hours=3)
    create(host,starts_at=start.isoformat(),ends_at=(start+timedelta(hours=1)).isoformat())
    with SessionLocal() as db:
        queue_upcoming_events(db,now)
        job = db.scalar(select(NotificationEmail).where(NotificationEmail.recipient_id==organizer['id']))
        job.claim_token = 'worker-that-crashed'
        job.next_attempt_at = int((now+timedelta(seconds=30)).timestamp())
        db.commit()
    sink = MailSink()
    deliver_one(job.id,sink,now)
    assert not sink.sent
    deliver_one(job.id,sink,now+timedelta(seconds=31))
    deliver_one(job.id,sink,now+timedelta(seconds=32))
    assert len(sink.sent)==1
