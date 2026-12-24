import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

_client: MongoClient | None = None
_indexes_ready = False


def get_database():
    """Return the configured MongoDB database, reusing a single MongoClient."""
    global _client
    if _client is None:
        uri = os.getenv("MONGODB_URI", "").strip()
        if not uri:
            raise RuntimeError("MONGODB_URI is missing from environment.")
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)

    db_name = os.getenv("MONGODB_DB", "").strip()
    if not db_name:
        raise RuntimeError("MONGODB_DB is missing from environment.")

    return _client[db_name]


def ping_db() -> None:
    """Ping MongoDB to verify that the database connection works."""
    get_database().command("ping")


def get_users_collection():
    """Return the users collection, ensuring a unique index on email."""
    global _indexes_ready
    users = get_database()["users"]
    if not _indexes_ready:
        users.create_index("email", unique=True)
        _indexes_ready = True
    return users
