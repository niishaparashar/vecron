"""Email password recovery, with server-only short-lived credentials."""
import hashlib
import hmac
import logging
import os
import secrets
import time

import psycopg
from psycopg.rows import dict_row
import requests
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

from app.routes.auth import hash_password, _normalize_email, _validate_email

router = APIRouter(prefix="/auth/password-reset", tags=["Auth"])
logger = logging.getLogger(__name__)
GENERIC = "If an account exists for that email, a verification code will be sent. Check your inbox and spam folder."
INVALID = "The code or reset session is invalid or expired. Request a new code."


class EmailRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class VerifyRequest(EmailRequest):
    code: str = Field(pattern=r"^[0-9]{6}$")


class ResetRequest(EmailRequest):
    reset_token: SecretStr = Field(min_length=32, max_length=128)
    new_password: SecretStr = Field(min_length=12, max_length=72)


def settings():
    secret = os.getenv("PASSWORD_RESET_SECRET", "")
    api_key = os.getenv("BREVO_API_KEY", "")
    sender = os.getenv("BREVO_SENDER_EMAIL", "")
    jwt_secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret) < 32 or len(jwt_secret) < 32 or not api_key or not sender:
        raise HTTPException(503, "Password recovery is not configured yet.")
    return secret, api_key, sender


def digest(secret, namespace, value):
    return hmac.new(secret.encode(), f"{namespace}:{value}".encode(), hashlib.sha256).hexdigest()


def connection():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def allowed(conn, scope, subject, period, maximum, secret):
    """Atomic fixed-window limiter shared by workers and service instances."""
    now = int(time.time())
    window = now // period
    key = digest(secret, scope, subject)
    row = conn.execute("""
        INSERT INTO password_reset_limits(scope, key_digest, window_id, expires_at, hits)
        VALUES (%s, %s, %s, to_timestamp(%s), 1)
        ON CONFLICT (scope, key_digest, window_id) DO UPDATE
        SET hits = LEAST(password_reset_limits.hits + 1, %s)
        RETURNING hits
    """, (scope, key, window, (window + 1) * period, maximum + 1)).fetchone()
    return row["hits"] <= maximum


def client_key(request):
    # Use the ASGI peer as resolved by the trusted server proxy configuration.
    return request.client.host if request.client else "unknown"


def send_otp(email, code, api_key, sender):
    try:
        response = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": api_key, "accept": "application/json"},
            json={
                "sender": {"email": sender, "name": "Vecron"},
                "to": [{"email": email}],
                "subject": "Your Vecron password reset code",
                "textContent": f"Your Vecron verification code is {code}. It expires in 10 minutes. If you did not request a reset, ignore this email. Never share this code.",
            },
            timeout=10,
        )
        if not 200 <= response.status_code < 300:
            logger.warning("Password reset email provider returned HTTP %s", response.status_code)
    except requests.RequestException:
        # Never log provider responses, recipient addresses, credentials or OTPs.
        logger.warning("Password reset email delivery request failed")


@router.post("/request")
def request_code(payload: EmailRequest, request: Request, background_tasks: BackgroundTasks):
    secret, api_key, sender = settings()
    email = _normalize_email(payload.email)
    _validate_email(email)
    with connection() as conn:
        conn.execute("DELETE FROM password_reset_limits WHERE expires_at < now()")
        conn.execute("DELETE FROM password_reset_challenges WHERE expires_at < now() AND (token_expires_at IS NULL OR token_expires_at < now())")
        # Global cap protects the mail quota; IP/email caps limit targeted abuse.
        if not allowed(conn, "request-global", "all", 900, 100, secret):
            return {"message": GENERIC}
        if not allowed(conn, "request-ip", client_key(request), 900, 10, secret):
            return {"message": GENERIC}
        if not allowed(conn, "request-email", email, 900, 3, secret):
            return {"message": GENERIC}
        if not allowed(conn, "request-cooldown", email, 60, 1, secret):
            return {"message": GENERIC}
        user = conn.execute("SELECT user_id, email FROM users WHERE lower(email)=%s", (email,)).fetchone()
        if user is None:
            return {"message": GENERIC}
        uid = user["user_id"]
        code = f"{secrets.randbelow(1000000):06d}"
        code_digest = digest(secret, f"otp:{uid}", code)
        saved = conn.execute("""
            INSERT INTO password_reset_challenges(user_id, code_digest, expires_at, attempts_left)
            VALUES (%s, %s, now() + interval '10 minutes', 5)
            ON CONFLICT(user_id) DO UPDATE SET
                code_digest=EXCLUDED.code_digest, expires_at=EXCLUDED.expires_at,
                attempts_left=5, token_digest=NULL, token_expires_at=NULL, requested_at=now()
            WHERE password_reset_challenges.requested_at <= now() - interval '60 seconds'
            RETURNING user_id
        """, (uid, code_digest)).fetchone()
        if not saved:
            return {"message": GENERIC}
    # Return the same message for known and unknown email addresses; send after commit.
    background_tasks.add_task(send_otp, user["email"], code, api_key, sender)
    return {"message": GENERIC}


@router.post("/verify")
def verify_code(payload: VerifyRequest, request: Request):
    secret, _, _ = settings()
    email = _normalize_email(payload.email)
    _validate_email(email)
    token = None
    with connection() as conn:
        ip_ok = allowed(conn, "verify-ip", client_key(request), 900, 30, secret)
        email_ok = allowed(conn, "verify-email", email, 900, 15, secret) if ip_ok else False
        if email_ok:
            row = conn.execute("""
                SELECT c.*, c.expires_at > now() AS valid
                FROM password_reset_challenges c JOIN users u ON u.user_id=c.user_id
                WHERE lower(u.email)=%s FOR UPDATE OF c
            """, (email,)).fetchone()
            if row and row["valid"] and row["attempts_left"] > 0 and row["code_digest"]:
                match = hmac.compare_digest(row["code_digest"], digest(secret, f"otp:{row['user_id']}", payload.code))
                if match:
                    token = secrets.token_urlsafe(32)
                    conn.execute("""
                        UPDATE password_reset_challenges SET code_digest=NULL, attempts_left=0,
                            token_digest=%s, token_expires_at=now()+interval '10 minutes'
                        WHERE user_id=%s
                    """, (digest(secret, f"reset:{row['user_id']}", token), row["user_id"]))
                else:
                    conn.execute("UPDATE password_reset_challenges SET attempts_left=attempts_left-1 WHERE user_id=%s",
                                 (row["user_id"],))
    # Raise only after commit so failed guesses still decrement attempts.
    if not token:
        raise HTTPException(400, INVALID)
    return {"reset_token": token, "message": "Code verified."}


@router.post("/complete")
def complete_reset(payload: ResetRequest, request: Request):
    secret, _, _ = settings()
    email = _normalize_email(payload.email)
    _validate_email(email)
    changed = False
    with connection() as conn:
        if allowed(conn, "complete-ip", client_key(request), 900, 15, secret):
            row = conn.execute("""
                SELECT c.*, c.token_expires_at > now() AS valid
                FROM password_reset_challenges c JOIN users u ON u.user_id=c.user_id
                WHERE lower(u.email)=%s FOR UPDATE OF c
            """, (email,)).fetchone()
            if row and row["valid"] and row["token_digest"] and hmac.compare_digest(
                row["token_digest"],
                digest(secret, f"reset:{row['user_id']}", payload.reset_token.get_secret_value()),
            ):
                conn.execute("UPDATE users SET password_hash=%s, auth_version=auth_version+1 WHERE user_id=%s",
                             (hash_password(payload.new_password.get_secret_value()), row["user_id"]))
                conn.execute("DELETE FROM password_reset_challenges WHERE user_id=%s", (row["user_id"],))
                changed = True
    if not changed:
        raise HTTPException(400, INVALID)
    return {"message": "Password changed. Please sign in with your new password."}
