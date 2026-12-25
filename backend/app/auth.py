from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import logging
import os
from pathlib import Path
import secrets
import smtplib
import time

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from .db import get_password_resets_collection, get_users_collection

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is missing from environment.")

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
RESET_TOKEN_EXPIRE_MINUTES = 15
RESET_RATE_LIMIT = 3
RESET_RATE_WINDOW_SECONDS = 60

logger = logging.getLogger(__name__)
password_hasher = PasswordHash.recommended()
security = HTTPBearer(auto_error=False)
_reset_attempts: dict[str, deque[float]] = defaultdict(deque)

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1)
    password: str = Field(min_length=8, max_length=128)


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _check_reset_rate_limit(key: str) -> None:
    now = time.monotonic()
    bucket = _reset_attempts[key]
    while bucket and now - bucket[0] > RESET_RATE_WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= RESET_RATE_LIMIT:
        raise HTTPException(
            status_code=429,
            detail="Too many password reset requests. Please try again later.",
        )
    bucket.append(now)


def _create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": user_id, "iat": now, "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated.")

    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
        )
        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            raise HTTPException(status_code=401, detail="Invalid or expired token.")
        object_id = ObjectId(user_id)
    except (jwt.PyJWTError, InvalidId):
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    try:
        users = get_users_collection()
        user = users.find_one({"_id": object_id})
    except Exception:
        logger.exception("Failed to load current user")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    password_changed_at = user.get("password_changed_at")
    if password_changed_at is not None:
        if password_changed_at.tzinfo is None:
            password_changed_at = password_changed_at.replace(tzinfo=timezone.utc)
        iat = payload.get("iat")
        if not isinstance(iat, (int, float)) or datetime.fromtimestamp(iat, tz=timezone.utc) < password_changed_at:
            raise HTTPException(status_code=401, detail="Invalid or expired token.")

    return {"id": str(user["_id"]), "email": user["email"]}


@router.post("/register", status_code=201)
def register(payload: RegisterRequest):
    email = payload.email.strip().lower()
    password_hash = password_hasher.hash(payload.password)

    try:
        users = get_users_collection()
        result = users.insert_one(
            {
                "email": email,
                "password_hash": password_hash,
                "created_at": datetime.now(timezone.utc),
            }
        )
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Email is already registered.")
    except Exception:
        logger.exception("Failed to register user")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    return {"id": str(result.inserted_id), "email": email}


@router.post("/login")
def login(payload: LoginRequest):
    email = payload.email.strip().lower()

    try:
        users = get_users_collection()
        user = users.find_one({"email": email})
    except Exception:
        logger.exception("Failed to look up user during login")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if user is None or not password_hasher.verify(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = _create_access_token(str(user["_id"]))
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    return current_user


def _send_reset_email(to_email: str, reset_link: str) -> None:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port_raw = os.getenv("SMTP_PORT", "587").strip()
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_APP_PASSWORD", "").strip()

    if not smtp_host or not smtp_user or not smtp_password:
        logger.error("SMTP configuration is incomplete; reset email not sent.")
        return

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        logger.error("Invalid SMTP_PORT value; reset email not sent.")
        return

    msg = EmailMessage()
    msg["Subject"] = "DocuMind password reset"
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.set_content(
        "Use the link below to reset your DocuMind password (valid for 15 minutes):\n\n"
        f"{reset_link}\n\n"
        "If you did not request this, you can ignore this email."
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
    except Exception:
        logger.exception("Failed to send password reset email")


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
):
    email = payload.email.strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    _check_reset_rate_limit(f"ip:{client_ip}")
    _check_reset_rate_limit(f"email:{email}")

    try:
        users = get_users_collection()
        user = users.find_one({"email": email})
        if user is not None:
            token = secrets.token_urlsafe(32)
            now = datetime.now(timezone.utc)
            resets = get_password_resets_collection()
            resets.delete_many({"user_id": str(user["_id"])})
            resets.insert_one(
                {
                    "user_id": str(user["_id"]),
                    "token_hash": _hash_reset_token(token),
                    "expires_at": now + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES),
                    "created_at": now,
                }
            )
            frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")
            reset_link = f"{frontend_url}/?reset_token={token}"
            background_tasks.add_task(_send_reset_email, email, reset_link)
    except Exception:
        logger.exception("Failed to process forgot-password request")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    return {
        "message": "If an account with that email exists, a password reset link has been generated."
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest):
    token_hash = _hash_reset_token(payload.token.strip())

    try:
        resets = get_password_resets_collection()
        reset_doc = resets.find_one_and_delete({"token_hash": token_hash})
    except Exception:
        logger.exception("Failed to verify password reset token")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if reset_doc is None:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    expires_at = reset_doc["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    now = datetime.now(timezone.utc)
    new_hash = password_hasher.hash(payload.password)

    try:
        users = get_users_collection()
        users.update_one(
            {"_id": ObjectId(reset_doc["user_id"])},
            {"$set": {"password_hash": new_hash, "password_changed_at": now}},
        )
    except Exception:
        logger.exception("Failed to update password")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    return {"message": "Password has been reset. Please log in."}
