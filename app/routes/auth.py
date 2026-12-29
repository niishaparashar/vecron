from fastapi import APIRouter, HTTPException, Depends
from starlette.requests import Request
from fastapi.responses import HTMLResponse
from passlib.context import CryptContext
import re
import os
import json
import secrets
from datetime import datetime
from app.database import get_db
from app.schemas import RegisterSchema, LoginSchema, ProfileSchema, ProfileUpdateSchema
from app.core.deps import get_current_user, require_profile_owner
from app.core.security import signing_key
from authlib.integrations.starlette_client import OAuth

router= APIRouter(prefix="/auth", tags=["Auth"])
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "vecr0n.adm1n@gmail.com").strip().lower()

oauth = OAuth()
oauth.register(
    name='google',
    client_id=os.getenv('GOOGLE_CLIENT_ID', 'dummy-google-client-id'),
    client_secret=os.getenv('GOOGLE_CLIENT_SECRET', 'dummy-google-client-secret'),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    api_base_url='https://openidconnect.googleapis.com/v1/',
    client_kwargs={'scope': 'openid email profile'}
)


def _oauth_configured(provider: str) -> bool:
    if provider == "google":
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
        return bool(client_id and client_secret and not client_id.startswith("dummy-") and not client_secret.startswith("dummy-"))
    return False


def _get_redirect_uri(provider: str) -> str:
    base_url = os.getenv("APP_BASE_URL", "").strip()
    if not base_url:
        port = os.getenv("PORT", "8006").strip() or "8006"
        base_url = f"http://localhost:{port}"
    return f"{base_url}/auth/callback/{provider}"

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

def _validate_email(email: str):
    if not email:
        raise HTTPException(status_code=400, detail="Email is required")
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=400, detail="Invalid email format")


def _validate_non_empty(value: str, message: str):
    if not value:
        raise HTTPException(status_code=400, detail=message)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password:str) -> str:
    return pwd_context.hash(password[:72])

def verify_password(password:str, hashed:str)-> bool:
    return pwd_context.verify(password[:72], hashed)

#-------------REGISTER-----------------------
@router.post("/register")
def register(user: RegisterSchema):
    signing_key()
    email = _normalize_email(user.email)
    full_name = user.full_name.strip()
    password = user.password

    _validate_non_empty(full_name, "Full name is required")
    _validate_email(email)
    if not password:
        raise HTTPException(status_code=400, detail="Password is required")
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT user_id FROM users WHERE email=?", (email,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_pw = hash_password(password)

    cursor.execute("""
        INSERT INTO users (full_name, email, password_hash, joined_on)
        VALUES (?,?,?,?)
        RETURNING user_id
    """, (
        full_name,
        email,
        hashed_pw,
        datetime.now().isoformat()
    ))

    row = cursor.fetchone()
    user_id = row["user_id"]
    conn.commit()
    conn.close()

    from app.core.security import create_access_token
    access_token = create_access_token(
        data={"sub": str(user_id), "version": 0}
    )

    return {
        "message": "Registered",
        "user_id": user_id,
        "access_token": access_token,
        "is_admin": False,
        "profile_completed": 0,
    }

#------------------LOGIN------------------------
@router.post("/login")
def login(user: LoginSchema):
    signing_key()
    email = _normalize_email(user.email)
    password = user.password

    _validate_email(email)
    if not password:
        raise HTTPException(status_code=400, detail="Password is required")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT user_id, password_hash, full_name, email, is_admin, profile_completed, auth_version
        FROM users
        WHERE LOWER(email)=?
    """, (email,))

    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    user_id, password_hash, full_name, email, is_admin, profile_completed, auth_version = row

    if password == "OAUTH_USER_PLACEHOLDER_PASS" or not verify_password(password, password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    from app.core.security import create_access_token

    access_token = create_access_token(
        data={"sub": str(user_id), "version": auth_version}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user_id,
        "full_name": full_name,
        "email": email,
        "is_admin": bool(is_admin),
        "profile_completed": bool(profile_completed),
    }


#-----------------COMPLETE PROFILE-----------------------
@router.post("/complete-profile")
def complete_profile(data: ProfileSchema, current_user_id: int = Depends(get_current_user)):
    owner_id = require_profile_owner(data.user_id, current_user_id)
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE users
            SET experience_level=?, preferred_category=?, skills=?, preferred_location=?, preferred_workplace=?,
            profile_completed =1
            WHERE user_id=?
        """, (
            data.experience_level,
            data.preferred_category,
            data.skills,
            data.preferred_location,
            data.preferred_workplace,
            owner_id
        ))
        conn.commit()
    finally:
        conn.close()
    return {"message": "profile updated"}


@router.put("/update-profile")
def update_profile(data: ProfileUpdateSchema, current_user_id: int = Depends(get_current_user)):
    owner_id = require_profile_owner(data.user_id, current_user_id)
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE users
            SET
                experience_level = COALESCE(?, experience_level),
                preferred_category = COALESCE(?, preferred_category),
                skills = COALESCE(?, skills),
                preferred_location = COALESCE(?, preferred_location),
                preferred_workplace = COALESCE(?, preferred_workplace),
                preferred_employment_type = COALESCE(?, preferred_employment_type)
            WHERE user_id = ?
        """, (
            data.experience_level,
            data.preferred_category,
            data.skills,
            data.preferred_location,
            data.preferred_workplace,
            data.preferred_employment_type,
            owner_id
        ))
        conn.commit()
    finally:
        conn.close()
    return {"message": "Profile updated successfully"}


#----------view ur profile------------
@router.get("/me/{user_id}")
def get_my_profile(user_id: int, current_user_id: int = Depends(get_current_user)):
    owner_id = require_profile_owner(user_id, current_user_id)
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                full_name,
                email,
                experience_level,
                skills,
                preferred_category,
                preferred_workplace,
                preferred_employment_type,
                preferred_location
            FROM users
            WHERE user_id = ?
        """, (owner_id,))
        row = cursor.fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    return dict(row)


#------------------OAUTH HELPERS & ROUTERS------------------------

def handle_oauth_user(email: str, full_name: str):
    signing_key()
    email = email.lower().strip()
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT user_id, full_name, is_admin, profile_completed, auth_version FROM users WHERE email=?", (email,))
    row = cursor.fetchone()

    profile_completed = 0
    is_admin = 0
    auth_version = 0

    if row:
        user_id, existing_name, is_admin, profile_completed, auth_version = row
        # If OAuth provides a name but we don't have it, update it
        if not existing_name and full_name:
            cursor.execute("UPDATE users SET full_name=? WHERE user_id=?", (full_name, user_id))
            conn.commit()
    else:
        # Create a new user with placeholder password hash
        hashed_pw = hash_password(secrets.token_urlsafe(48))
        cursor.execute("""
            INSERT INTO users (full_name, email, password_hash, is_admin, profile_completed, joined_on)
            VALUES (?, ?, ?, 0, 0, ?)
            RETURNING user_id
        """, (full_name, email, hashed_pw, datetime.now().isoformat()))
        row = cursor.fetchone()
        user_id = row["user_id"]
        conn.commit()

    conn.close()

    from app.core.security import create_access_token
    access_token = create_access_token(data={"sub": str(user_id), "version": auth_version})

    payload = {
        "access_token": access_token,
        "user_id": user_id,
        "full_name": full_name,
        "user_email": email,
        "is_admin": "true" if is_admin else "false",
        "profile_completed": str(profile_completed),
    }

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>OAuth Success</title>
    </head>
    <body>
        <p>Signing you in, please wait...</p>
        <script>
            const oauthPayload = {json.dumps(payload)};
            Object.entries(oauthPayload).forEach(([key, value]) => {{
                localStorage.setItem(key, String(value));
            }});
            window.location.href = Number(oauthPayload.profile_completed) === 1 ? "/dashboard.html" : "/profile.html";
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=200)

@router.get("/login/google")
async def google_login(request: Request):
    if not _oauth_configured("google"):
        raise HTTPException(
            status_code=503,
            detail="Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET, then restart the server.",
        )
    redirect_uri = _get_redirect_uri("google")
    return await oauth.google.authorize_redirect(request, redirect_uri)

@router.get("/callback/google", name="google_callback")
async def google_callback(request: Request):
    try:
        token = await oauth.google.authorize_access_token(request)
        try:
            user_info = await oauth.google.parse_id_token(request, token)
        except Exception:
            response = await oauth.google.get("userinfo", token=token)
            user_info = response.json()
        if not user_info:
            raise HTTPException(status_code=400, detail="Google authentication failed")
        email = user_info.get('email')
        full_name = user_info.get('name') or user_info.get('given_name') or "Google User"
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Google OAuth error: {str(e)}")

    if not email:
        raise HTTPException(status_code=400, detail="Email not provided by Google")

    return handle_oauth_user(email, full_name)
