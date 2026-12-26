"""Mail for the portal's own accounts (SMTP_HOST set; else none is sent and no page offers it):
a mail address's verification link and the sign-in link. Plain text, one recipient, sent by
smtplib with STARTTLS (SMTP_SECURITY=starttls, the default) or implicit TLS (tls), the server's
certificate checked, within SEND_SECONDS."""

from __future__ import annotations

import dataclasses
import email.message
import smtplib
import ssl

SEND_SECONDS = 10.0


class MailFailed(Exception):
    """A mail that could not be sent (the reason for the log alone)."""


@dataclasses.dataclass(frozen=True)
class Mailer:
    """The SMTP server and the sender."""

    host: str
    port: int
    sender: str
    security: str = "starttls"
    user: str = ""
    password: str = ""

    def send(self, to: str, subject: str, body: str) -> None:
        """One plain-text mail; MailFailed when it cannot be sent."""
        message = email.message.EmailMessage()
        message["From"], message["To"], message["Subject"] = self.sender, to, subject
        message.set_content(body)
        context = ssl.create_default_context()
        try:
            if self.security == "tls":
                connection: smtplib.SMTP = smtplib.SMTP_SSL(self.host, self.port, timeout=SEND_SECONDS, context=context)
            else:
                connection = smtplib.SMTP(self.host, self.port, timeout=SEND_SECONDS)
            with connection:
                if self.security != "tls":
                    connection.starttls(context=context)
                if self.user:
                    connection.login(self.user, self.password)
                connection.send_message(message)
        except (OSError, smtplib.SMTPException) as error:
            raise MailFailed(f"{type(error).__name__}") from error
