"""Server-to-server Supabase Auth. Provider credentials never become app cookies."""
import hashlib
import os
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import HTTPException


def mode():
    return os.getenv('AUTH_MODE', 'local')


@dataclass(frozen=True)
class Identity:
    subject: str
    email: str
    name: str
    access_token: str


class Supabase:
    def __init__(self):
        url = os.getenv('SUPABASE_URL', '').rstrip('/')
        key = os.getenv('SUPABASE_PUBLISHABLE_KEY', '')
        parts = urlsplit(url)
        if (parts.scheme != 'https' or not parts.hostname or parts.username
                or parts.path or parts.query or parts.fragment or not key.startswith('sb_publishable_')):
            raise HTTPException(503, 'Account sign-in is not configured. Please contact LocalHands support.')
        self.issuer = url + '/auth/v1'
        self.key = key

    @property
    def session_prefix(self):
        return 'sb.' + hashlib.sha256(self.issuer.encode()).hexdigest()[:24] + '.'

    def call(self, method, path, body, token=None):
        headers = {'apikey': self.key}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        try:
            result = httpx.request(method, self.issuer + path, json=body, headers=headers, timeout=10)
        except httpx.HTTPError:
            raise HTTPException(503, 'The account service is unavailable. Try again shortly.') from None
        if result.status_code == 429:
            raise HTTPException(429, 'Please wait before trying again.')
        if not 200 <= result.status_code < 500:
            raise HTTPException(503, 'The account service is unavailable. Try again shortly.')
        try:
            payload = result.json() if result.content else {}
            if not isinstance(payload, dict):
                raise ValueError
        except ValueError:
            raise HTTPException(503, 'The account service returned an unexpected response.') from None
        return result.is_success, payload

    def signup(self, email, password, name):
        ok, payload = self.call('POST', '/signup', {'email': email, 'password': password, 'data': {'display_name': name}})
        if not ok and payload.get('error_code') not in {'user_already_exists', 'email_exists'}:
            if payload.get('error_code') == 'weak_password':
                raise HTTPException(422, 'Choose a stronger password and try again.')
            raise HTTPException(422, 'Could not send a confirmation email. Check the address or try again later.')
        # An immediate session means the project has auto-confirm enabled. Fail closed.
        if payload.get('access_token'):
            raise HTTPException(503, 'Email confirmation must be enabled before people can sign up.')

    def request_email(self, email, recovery=False):
        path, body = ('/recover', {'email': email}) if recovery else ('/resend', {'email': email, 'type': 'signup'})
        ok, payload = self.call('POST', path, body)
        if not ok and payload.get('error_code') not in {'user_not_found', 'email_not_confirmed', 'email_exists'}:
            raise HTTPException(503, 'Email delivery is unavailable. Try again shortly.')

    def login(self, email, password):
        ok, payload = self.call('POST', '/token?grant_type=password', {'email': email, 'password': password})
        if not ok:
            if payload.get('error_code') == 'email_not_confirmed':
                raise HTTPException(403, 'Confirm your email before signing in. You can request a new confirmation link below.')
            raise HTTPException(401, 'Email or password is incorrect.')
        return self.identity(payload)

    def verify(self, token_hash, recovery=False):
        ok, payload = self.call('POST', '/verify', {'token_hash': token_hash, 'type': 'recovery' if recovery else 'email'})
        if not ok:
            raise HTTPException(400, 'This link has expired or was already used. Request a fresh link and try again.')
        return self.identity(payload)

    def set_password(self, identity, password):
        ok, payload = self.call('PUT', '/user', {'password': password}, identity.access_token)
        if not ok:
            if payload.get('error_code') in {'weak_password', 'same_password'}:
                raise HTTPException(422, 'Choose a different, stronger password and request a fresh reset link.')
            raise HTTPException(400, 'Could not change the password. Request a fresh reset link and try again.')

    @staticmethod
    def identity(payload):
        # This is the successful response from our configured Auth endpoint, not
        # an unverified JWT or user data supplied by the client.
        user = payload.get('user')
        token = payload.get('access_token')
        try:
            if not isinstance(user, dict) or not user.get('email_confirmed_at') or not isinstance(token, str) or not token:
                raise ValueError
            subject = str(UUID(user['id']))
            email = user['email'].strip().lower()
            if not email or '@' not in email or len(email) > 200 or email.endswith('@example.invalid'):
                raise ValueError
            metadata = user.get('user_metadata')
            name = metadata.get('display_name') if isinstance(metadata, dict) else None
            return Identity(subject, email, (name.strip() if isinstance(name, str) else '')[:80] or 'LocalHands member', token)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise HTTPException(403, 'Sign-in requires a verified email address.') from None
