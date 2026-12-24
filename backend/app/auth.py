from datetime import datetime, timezone
import logging

from fastapi import APIRouter, HTTPException
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from .db import get_users_collection

logger = logging.getLogger(__name__)
password_hasher = PasswordHash.recommended()

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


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
