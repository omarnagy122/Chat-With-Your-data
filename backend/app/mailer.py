"""The one message this API sends, and the sender that carries it.

There is no mail account behind this project, so the sender is a seam chosen with `EMAIL_SENDER`:

- `console` (the default) writes the reset link to the log. The flow works end to end, and nothing
  has to be configured.
- `smtp` sends the same message through the standard library's `smtplib`, so it needs no new
  dependency: `SMTP_HOST`, `SMTP_PORT` (587 by default, and 25 skips STARTTLS), `SMTP_USER`,
  `SMTP_PASSWORD`, `MAIL_FROM`.
- a hosted sender (Resend, SendGrid) is one more class with the same `send_password_reset` method and
  one more name in `build_mailer`.

A sender that cannot send must never change the answer to a reset request: the router catches the
error, logs it, and still answers the same way it answers for an address with no account.
"""
import logging
import smtplib
from email.message import EmailMessage
from typing import Optional, Protocol
from urllib.parse import quote

from .config import settings

log = logging.getLogger("app.mailer")

RESET_SUBJECT = "Reset your Chat with Your Data password"
# Where the frontend keeps the page that reads ?token= from the link.
RESET_PATH = "/reset-password.html"


class Mailer(Protocol):
    """What the API needs from a sender: one message, one recipient."""

    def send_password_reset(self, to: str, link: str, ttl_minutes: int) -> None:
        """Deliver a password reset link to one address."""


def reset_body(link: str, ttl_minutes: int) -> str:
    """The body of the reset mail: the link, how long it lasts, and what to do if it was not you."""
    return (f"Someone asked to reset the password for this address on Chat with Your Data.\n\n"
            f"Open this link to set a new one, within {ttl_minutes} minutes:\n{link}\n\n"
            f"If it was not you, ignore this message: the password stays as it is.")


def reset_url(token: str) -> str:
    """The link a reset mail carries, built from APP_BASE_URL and the frontend's own page path."""
    return f"{settings.app_base_url.rstrip('/')}{RESET_PATH}?token={quote(token)}"


class ConsoleMailer:
    """Write the link to the log. The default, and the only sender that needs no configuration."""

    def send_password_reset(self, to: str, link: str, ttl_minutes: int) -> None:
        """Log the link at warning level, where uvicorn prints it with the rest of its output."""
        log.warning("password reset for %s: %s (valid for %d minutes)", to, link, ttl_minutes)


class SmtpMailer:
    """Send the reset mail over SMTP, with STARTTLS and a login when they are configured."""

    def __init__(self, host: str, port: int, user: str, password: str, sender: str) -> None:
        """Keep the connection settings; nothing is opened until a message is sent."""
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.sender = sender

    def send_password_reset(self, to: str, link: str, ttl_minutes: int) -> None:
        """Build the message and hand it to the server, closing the connection afterwards."""
        message = EmailMessage()
        message["Subject"] = RESET_SUBJECT
        message["From"] = self.sender
        message["To"] = to
        message.set_content(reset_body(link, ttl_minutes))
        with smtplib.SMTP(self.host, self.port, timeout=20) as smtp:
            smtp.ehlo()
            if self.port != 25:
                smtp.starttls()
                smtp.ehlo()
            if self.user:
                smtp.login(self.user, self.password)
            smtp.send_message(message)


def build_mailer(kind: str) -> Mailer:
    """The sender named by EMAIL_SENDER. An unknown name is a configuration error, said plainly."""
    if kind == "console":
        return ConsoleMailer()
    if kind == "smtp":
        if not settings.smtp_host:
            raise RuntimeError("EMAIL_SENDER=smtp needs SMTP_HOST set")
        return SmtpMailer(settings.smtp_host, settings.smtp_port, settings.smtp_user,
                          settings.smtp_password, settings.mail_from)
    raise RuntimeError(f"EMAIL_SENDER={kind!r} is not one of: console, smtp")


_mailer: Optional[Mailer] = None


def mailer() -> Mailer:
    """The sender for this process, built once."""
    global _mailer
    if _mailer is None:
        _mailer = build_mailer(settings.email_sender)
    return _mailer
