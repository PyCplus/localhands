"""TLS-only transport for opt-in notification email."""
import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.headerregistry import Address
from email.message import EmailMessage
from urllib.parse import urlsplit


@dataclass(frozen=True)
class MailTransport:
    host: str
    port: int
    username: str
    password: str = field(repr=False)
    sender: Address
    app_url: str
    implicit_tls: bool

    def send(self, key: str, recipient: str, subject: str, text: str):
        self._deliver(key,recipient,subject,f'{text}\n\nOpen LocalHands: {self.app_url}\n\nYou can change these emails in Settings.')

    def send_verification(self, key: str, recipient: str, code: str):
        self._deliver(key,recipient,'Your LocalHands email verification code',
                      f'Enter this code in LocalHands Settings within 15 minutes:\n\n{code}\n\nIf you did not request this code, you can ignore this email.')

    def _deliver(self, key: str, recipient: str, subject: str, text: str):
        message = EmailMessage()
        message['From'] = self.sender
        message['To'] = Address(addr_spec=recipient)
        message['Subject'] = subject
        message['Message-ID'] = f'<{key}@{self.sender.domain}>'
        message.set_content(text)
        context = ssl.create_default_context()
        if self.implicit_tls:
            connection = smtplib.SMTP_SSL(self.host, self.port, timeout=10, context=context)
        else:
            connection = smtplib.SMTP(self.host, self.port, timeout=10)
        try:
            if not self.implicit_tls:
                connection.starttls(context=context)
            connection.login(self.username, self.password)
            connection.send_message(message)
        finally:
            connection.close()


def configured_transport() -> MailTransport | None:
    if os.getenv('LOCALHANDS_HACKATHON_DEMO') == '1' or os.getenv('NOTIFICATION_EMAIL_ENABLED') != '1':
        return None
    host = os.getenv('NOTIFICATION_SMTP_HOST', '').strip()
    username = os.getenv('NOTIFICATION_SMTP_USER', '')
    password = os.getenv('NOTIFICATION_SMTP_PASSWORD', '')
    url = os.getenv('NOTIFICATION_APP_URL', '').strip()
    security = os.getenv('NOTIFICATION_SMTP_SECURITY', 'starttls')
    if not host or not username or not password or security not in {'starttls', 'tls'}:
        return None
    try:
        port = int(os.getenv('NOTIFICATION_SMTP_PORT', '465' if security == 'tls' else '587'))
        sender = Address(display_name='LocalHands', addr_spec=os.getenv('NOTIFICATION_SMTP_FROM', ''))
        parts = urlsplit(url)
        if not 1 <= port <= 65535 or not sender.domain or parts.scheme != 'https' or not parts.hostname or parts.username:
            return None
        if parts.query or parts.fragment or any(c in url for c in '\r\n'):
            return None
    except ValueError:
        return None
    return MailTransport(host, port, username, password, sender, url, security == 'tls')
