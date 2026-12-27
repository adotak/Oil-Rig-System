import os
import secrets
from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

import models
from database import SessionLocal, get_db, utcnow

# Without a configured key, use a random one: logins end when the server restarts, but nobody can
# forge a token by reading this file.
SECRET_KEY = os.getenv("OILRIG_SECRET_KEY") or secrets.token_hex(32)
ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(hours=24)
DEMO_PASSWORD = os.getenv("OILRIG_DEMO_PASSWORD", "password123")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/token")


def verify_password(plain_password, hashed_password):
    # bcrypt reads at most 72 bytes and rejects longer input.
    return bcrypt.checkpw(plain_password.encode()[:72], hashed_password.encode())


def get_password_hash(password):
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def get_user(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()


def create_access_token(username: str):
    from datetime import datetime, timezone

    expires = datetime.now(timezone.utc) + TOKEN_LIFETIME
    return jwt.encode({"sub": username, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)


def user_from_token(token: str, db: Session):
    """The token's user, or None if the token is invalid, expired or for a deleted user."""
    try:
        username = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM]).get("sub")
    except jwt.PyJWTError:
        return None
    return get_user(db, username) if username else None


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    user = user_from_token(token, db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_admin_user(current_user: models.User = Depends(get_current_user)):
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return current_user


def seed_users():
    with SessionLocal() as db:
        if db.query(models.User).count() == 0:
            hashed = get_password_hash(DEMO_PASSWORD)
            db.add_all([
                models.User(username="admin", hashed_password=hashed, role="Admin"),
                models.User(username="viewer", hashed_password=hashed, role="Viewer"),
            ])
            db.commit()
