"""Password hashing helpers (stdlib PBKDF2 — no extra deps)."""

from hashlib import pbkdf2_hmac
from secrets import compare_digest, token_hex

_PBKDF2_ITERS = 120_000


def hash_password(password: str) -> str:
    """Store as pbkdf2_sha256$iterations$salt$hexdigest."""
    salt = token_hex(16)
    digest = pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERS).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERS}${salt}${digest}"


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        algo, iters_s, salt, expected = password_hash.split("$", 3)
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    digest = pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        int(iters_s),
    ).hex()
    return compare_digest(digest, expected)
