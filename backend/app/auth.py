from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from .db import get_users_collection

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is missing from environment.")

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

logger = logging.getLogger(__name__)
password_hasher = PasswordHash.recommended()
security = HTTPBearer(auto_error=False)

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def _create_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": user_id, "exp": expire}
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
