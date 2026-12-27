import asyncio, os
from datetime import datetime, timedelta, timezone
import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWTError
from pwdlib import PasswordHash
from pymongo.errors import DuplicateKeyError
from database import db

_passwords = PasswordHash.recommended()
_dummy_hash = _passwords.hash("dummy-password-for-timing-equalization")
_bearer = HTTPBearer(auto_error=False)

def _secret():
    value = os.getenv("JWT_SECRET_KEY", "")
    if len(value.encode()) < 32:
        raise HTTPException(503, "Set JWT_SECRET_KEY to a random secret of at least 32 characters.")
    return value

def _expiry():
    try: minutes = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    except ValueError: raise HTTPException(503, "JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be an integer.")
    if not 5 <= minutes <= 1440: raise HTTPException(503, "JWT expiry must be between 5 and 1440 minutes.")
    return minutes

def issue_token(user_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": user_id, "iat": now, "exp": now + timedelta(minutes=_expiry())}, _secret(), algorithm="HS256")

def public_user(doc):
    return {"id": str(doc["_id"]), "email": doc["email"], "display_name": doc.get("display_name", "")}

async def register_user(email, password, display_name=""):
    await db.users.create_index("email", unique=True)
    if await db.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(409, "An account with this email already exists.")
    digest = await asyncio.to_thread(_passwords.hash, password)
    doc = {"email": email, "password_hash": digest, "display_name": display_name or email.split("@")[0], "created_at": datetime.now(timezone.utc)}
    try: result = await db.users.insert_one(doc)
    except DuplicateKeyError: raise HTTPException(409, "An account with this email already exists.")
    doc["_id"] = result.inserted_id
    return public_user(doc)

async def login_user(email, password):
    doc = await db.users.find_one({"email": email})
    valid = await asyncio.to_thread(_passwords.verify, password, doc["password_hash"] if doc else _dummy_hash)
    if not doc or not valid: raise HTTPException(401, "Incorrect email or password.", headers={"WWW-Authenticate":"Bearer"})
    return public_user(doc)

async def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)):
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Authentication required.", headers={"WWW-Authenticate":"Bearer"})
    try:
        payload = jwt.decode(credentials.credentials, _secret(), algorithms=["HS256"], options={"require":["sub","exp"]})
        subject = payload.get("sub")
        if not isinstance(subject, str) or not ObjectId.is_valid(subject): raise ValueError("invalid subject")
    except (PyJWTError, ValueError):
        raise HTTPException(401, "Invalid or expired access token.", headers={"WWW-Authenticate":"Bearer"})
    doc = await db.users.find_one({"_id": ObjectId(subject)})
    if not doc: raise HTTPException(401, "Account no longer exists.")
    return public_user(doc)

def workspace_scope(user_id, workspace):
    value = (workspace or "").strip()
    if not value or len(value) > 120: raise HTTPException(422, "Workspace ID must contain 1 to 120 characters.")
    return f"{user_id}::{value}"
