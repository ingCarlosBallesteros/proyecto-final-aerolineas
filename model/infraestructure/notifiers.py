"""Canales concretos: bandeja SQLite real y SMTP opcional con TLS verificado."""
from email.message import EmailMessage
import os
import smtplib
import ssl
from model.domain.validation import DomainError, email


class AppNotifier:
    def __init__(self, store):
        self._store = store

    def update(self, event):
        for recipient in event.recipients:
            self._store.add_notification(event, recipient)


class EmailNotifier:
    def __init__(self, host, port, sender, user='', password=''):
        self._host, self._port = host, port
        self._sender, self._user, self._password = email(sender), user, password

    @classmethod
    def from_environment(cls):
        host, sender = os.environ.get('AIRLINE_SMTP_HOST', ''), os.environ.get('AIRLINE_SMTP_FROM', '')
        if not host or not sender:
            raise DomainError('Para --email configura AIRLINE_SMTP_HOST y AIRLINE_SMTP_FROM.')
        try:
            port = int(os.environ.get('AIRLINE_SMTP_PORT', '587'))
            if not 1 <= port <= 65535: raise ValueError()
        except ValueError as error:
            raise DomainError('AIRLINE_SMTP_PORT debe ser un puerto válido.') from error
        user, password = os.environ.get('AIRLINE_SMTP_USER', ''), os.environ.get('AIRLINE_SMTP_PASSWORD', '')
        if bool(user) != bool(password):
            raise DomainError('Configura AIRLINE_SMTP_USER y AIRLINE_SMTP_PASSWORD juntos.')
        return cls(host, port, sender, user, password)

    def update(self, event):
        # Una conexión y un destinatario por mensaje: las direcciones no se comparten.
        failed = False
        for recipient in event.recipients:
            message = EmailMessage()
            message['From'], message['To'], message['Subject'] = self._sender, recipient, event.title
            message.set_content(event.message)
            try:
                with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
                    smtp.ehlo()
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                    if self._user:
                        smtp.login(self._user, self._password)
                    smtp.send_message(message)
            except Exception:
                failed = True
        if failed:
            raise RuntimeError('No pudieron entregarse uno o varios avisos por correo.')
