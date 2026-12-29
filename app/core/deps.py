from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.security import decode_access_token
from app.database import get_db

security = HTTPBearer()

def get_current_user(
        credentials: HTTPAuthorizationCredentials= Depends(security)
):
    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    try:
        user_id, version = int(payload["sub"]), int(payload.get("version", -1))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT auth_version FROM users WHERE user_id=?", (user_id,))
        row = cursor.fetchone()
    finally:
        conn.close()
    if not row or row["auth_version"] != version:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user_id

def require_profile_owner(requested_user_id: int | None, authenticated_user_id: int) -> int:
    """Legacy client IDs are assertions, never an authorization credential."""
    if requested_user_id is not None and requested_user_id != authenticated_user_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this profile")
    return authenticated_user_id


def get_current_admin(
        user_id: int = Depends(get_current_user)
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT is_admin FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    conn.close()

    if not row or not row["is_admin"]:
        raise HTTPException(status_code=403, detail="Not authorized as admin")
    
    return user_id
