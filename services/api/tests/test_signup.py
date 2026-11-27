import hashlib, uuid
from sqlalchemy import select
from fastapi.testclient import TestClient
from test_api import account
from app.main import app, limits
from app.db import SessionLocal,User,Session,UserProfile

def test_registration_creates_private_profile_and_session_atomically():
    c,u=account('New volunteer')
    p=c.get('/v1/profile').json()
    assert p['onboarding_completed'] is False and p['onboarding_step']==1
    assert p['address']=='' and p['skills']==[] and p['leaderboard_opt_in'] is False
    token=c.cookies.get('relaygraph_session')
    with SessionLocal() as db:
        assert db.get(UserProfile,u['id'])
        session=db.get(Session,hashlib.sha256(token.encode()).hexdigest())
        assert session.user_id==u['id'] and session.token_hash!=token
        assert db.get(User,u['id']).password!='a-good-test-password'
    assert c.get('/v1/me').json()['id']==u['id']

def test_email_confirmation_and_password_validation_before_creating_user():
    c=TestClient(app);limits.clear()
    for email in ['not-an-email','name@domain','bad..name@example.com','a b@example.com','a@-bad.example']:
        r=c.post('/v1/auth/register',json={'name':'Test','email':email,'password':'valid-password-123'})
        assert r.status_code==422
    email=uuid.uuid4().hex+'@test.example'
    r=c.post('/v1/auth/register',json={'name':'Test','email':email,'password':'valid-password-123','confirmation_password':'different-password'})
    assert r.status_code==422 and 'match' in r.json()['detail']
    with SessionLocal() as db:assert db.scalar(select(User).where(User.email==email)) is None
    assert c.post('/v1/auth/register',json={'name':'Test','email':email,'password':'          '}).status_code==422
    assert c.post('/v1/auth/register',json={'name':'   ','email':email,'password':'valid-password-123'}).status_code==422

def test_normalized_email_duplicate_handling_and_password_is_not_trimmed():
    c=TestClient(app);limits.clear();email=uuid.uuid4().hex+'@test.example';password='  actual password  '
    r=c.post('/v1/auth/register',json={'name':'  Example Neighbor  ','email':'  '+email.upper()+'  ','password':password,'confirmation_password':password})
    assert r.status_code==200,r.text
    assert r.json()['email']==email and r.json()['name']=='Example Neighbor'
    assert c.post('/v1/auth/register',json={'name':'Second','email':email,'password':'another-password'}).status_code==409
    assert c.post('/v1/auth/logout').status_code==200
    assert c.post('/v1/auth/login',json={'email':email,'password':password.strip()}).status_code==401
    assert c.post('/v1/auth/login',json={'email':email.upper(),'password':password}).status_code==200

def test_onboarding_resumes_and_completion_survives_returning_login():
    c,u=account('Returning volunteer');p=c.get('/v1/profile').json()
    p.update(skills=['Gardening'],onboarding_step=2)
    assert c.post('/v1/profile',json=p).status_code==200
    c.post('/v1/auth/logout')
    c.post('/v1/auth/login',json={'email':u['email'],'password':'a-good-test-password'})
    resumed=c.get('/v1/profile').json()
    assert resumed['onboarding_step']==2 and resumed['skills']==['Gardening']
    assert resumed['onboarding_completed'] is False
    resumed.update(city='Claremont',country='United States',address='PRIVATE TEST ADDRESS',onboarding_step=3,onboarding_completed=True)
    assert c.post('/v1/profile',json=resumed).status_code==200
    c.post('/v1/auth/logout');c.post('/v1/auth/login',json={'email':u['email'],'password':'a-good-test-password'})
    assert c.get('/v1/profile').json()['onboarding_completed'] is True
    other,_=account('Different volunteer')
    assert other.get('/v1/profile').json()['address']==''
    assert 'PRIVATE TEST ADDRESS' not in str(other.get('/v1/leaderboard').json())

def test_optional_onboarding_fields_can_all_be_skipped():
    c,_=account('Minimal profile');p=c.get('/v1/profile').json();p.update(onboarding_completed=True,onboarding_step=3)
    r=c.post('/v1/profile',json=p)
    assert r.status_code==200 and not r.json()['address'] and not r.json()['skills']
    config=c.get('/v1/auth/config').json()
    assert config['email_confirmation'] is False and config['password_recovery'] is False

def test_expired_session_cannot_access_profile():
    c,u=account('Expired session');token=c.cookies.get('relaygraph_session')
    with SessionLocal() as db:
        row=db.get(Session,hashlib.sha256(token.encode()).hexdigest());row.expires=0;db.commit()
    assert c.get('/v1/me').status_code==401
    assert c.get('/v1/profile').status_code==401
