"""Password hashing (scrypt from the standard library) and the HS256 access token."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from typing import Optional

from .config import ACCESS_TOKEN_TTL_SECONDS, settings

# scrypt cost parameters: 2**14 with r=8, p=1 is the usual interactive-login setting.
SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1
# Salt and derived-key sizes, in bytes.
SALT_BYTES = 16
KEY_BYTES = 32
# Bytes of entropy in a refresh token.
REFRESH_BYTES = 48
# Bytes of entropy in a password reset token.
RESET_BYTES = 32


def hash_password(password: str) -> str:
    """A scrypt hash encoded as scrypt$n$r$p$salt$key, so the parameters travel with the value."""
    salt = os.urandom(SALT_BYTES)
    key = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
                         dklen=KEY_BYTES)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${key.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time check of a password against a stored scrypt hash."""
    try:
        scheme, n, r, p, salt_hex, key_hex = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    try:
        key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=int(n), r=int(r),
                             p=int(p), dklen=len(bytes.fromhex(key_hex)))
    except ValueError:
        return False
    return hmac.compare_digest(key.hex(), key_hex)


def new_refresh_token() -> str:
    """A random refresh token; only its hash is stored."""
    return secrets.token_urlsafe(REFRESH_BYTES)


def new_reset_token() -> str:
    """A random password reset token; only its hash is stored, never the token itself."""
    return secrets.token_urlsafe(RESET_BYTES)


def hash_token(token: str) -> str:
    """SHA-256 of a token, which is what a table holds: a leaked table gives no usable token.

    The same function for a refresh token and a reset token: both are high-entropy random strings, so
    a fast hash is enough and there is nothing to brute-force.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def _b64(raw: bytes) -> str:
    """Base64url without padding, as JWT wants it."""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    """Base64url decode, restoring the padding that was stripped."""
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_access_token(user_id: uuid.UUID, token_version: int) -> str:
    """A short-lived HS256 token carrying the user id in sub and the account's token version."""
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    now = int(time.time())
    claims = {"sub": str(user_id), "ver": token_version, "iat": now,
              "exp": now + ACCESS_TOKEN_TTL_SECONDS}
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    signing_input = f"{header}.{body}"
    signature = hmac.new(settings.secret_key.encode(), signing_input.encode(), hashlib.sha256)
    return f"{signing_input}.{_b64(signature.digest())}"


def read_access_token(token: str) -> Optional[tuple[uuid.UUID, int]]:
    """The user id and token version in a valid, unexpired token, or None."""
    try:
        header, body, signature = token.split(".")
        expected = hmac.new(settings.secret_key.encode(), f"{header}.{body}".encode(),
                            hashlib.sha256).digest()
        if not hmac.compare_digest(_b64(expected), signature):
            return None
        claims = json.loads(_unb64(body))
        if int(claims["exp"]) < int(time.time()):
            return None
        return uuid.UUID(claims["sub"]), int(claims["ver"])
    except (ValueError, KeyError, TypeError):
        return None
