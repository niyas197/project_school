<<<<<<< Updated upstream
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from passlib.context import CryptContext
from uuid import uuid4
from sqlalchemy.orm import Session
from .config import settings
from . import models


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
=======
# app/auth.py
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from uuid import uuid4

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from passlib.context import CryptContext
import jwt  # PyJWT

from .database import get_db
from .config import settings
from . import models

# ---------------------------------------------------------------------
# Password hashing helpers
# ---------------------------------------------------------------------
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
>>>>>>> Stashed changes

def hash_password(password: str) -> str:
    return _pwd.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return _pwd.verify(plain_password, hashed_password)

# ---------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------
def _now() -> datetime:
    return datetime.now(timezone.utc)

def create_access_token(sub: str) -> str:
    """Short-lived access token (minutes)."""
    payload = {
        "sub": sub,
        "type": "access",
        "iat": int(_now().timestamp()),
        "exp": int((_now() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

def create_refresh_token(user_id: int, db: Session) -> str:
    """Long-lived refresh token (days) + persist jti in DB."""
    jti = uuid4().hex
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "jti": jti,
        "iat": int(_now().timestamp()),
        "exp": int((_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).timestamp()),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

    row = models.RefreshToken(
        jti=jti,
        user_id=user_id,
        revoked=False,
        created_at=_now(),
        expires_at=_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(row)
    db.commit()
    return token

def decode_token(token: str) -> Dict[str, Any]:
    """Decode & validate a JWT, raising ValueError on any problem."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise ValueError("expired")
    except jwt.PyJWTError:
        raise ValueError("invalid")

def revoke_refresh_token_by_jti(jti: str, db: Session) -> None:
    row = db.query(models.RefreshToken).filter(models.RefreshToken.jti == jti).first()
    if row:
        row.revoked = True
        db.add(row)
        db.commit()

def revoke_all_refresh_tokens_for_user(user_id: int, db: Session) -> int:
    rows = db.query(models.RefreshToken).filter(
        models.RefreshToken.user_id == user_id,
        models.RefreshToken.revoked == False  # noqa: E712
    ).all()
    for r in rows:
        r.revoked = True
        db.add(r)
    db.commit()
    return len(rows)

# ---------------------------------------------------------------------
# FastAPI dependency helpers (what your routers call)
# ---------------------------------------------------------------------
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

<<<<<<< Updated upstream
# Passwords
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# JWT creation
def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


ALGO = settings.JWT_ALGORITHM


def create_access_token(sub: str) -> str:
    expire = _now_utc() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": sub, "type": "access", "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGO)


def create_refresh_token(user_id: int, db: Session) -> str:
    jti = uuid4().hex
    expire = _now_utc() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {"sub": str(user_id), "jti": jti, "type": "refresh", "exp": expire}
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGO)


    db.add(models.RefreshToken(jti=jti, user_id=user_id, expires_at=expire))
    db.commit()
    return token


# Validate & revoke
def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGO])
    except JWTError as e:
        raise ValueError(str(e))




def revoke_refresh_token_by_jti(jti: str, db: Session) -> None:
    row = db.query(models.RefreshToken).filter(models.RefreshToken.jti == jti, models.RefreshToken.revoked == False).first()
    if row:
        row.revoked = True
    db.add(row)
    db.commit()


def revoke_all_refresh_tokens_for_user(user_id: int, db: Session) -> int:
    q = db.query(models.RefreshToken).filter(models.RefreshToken.user_id == user_id, models.RefreshToken.revoked == False)
    count = 0
    for row in q.all():
        row.revoked = True
        db.add(row)
        count += 1
    db.commit()
    return count
=======
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> models.User:
    """
    Validate the incoming Bearer access token and return the User row.
    Ensures it's an ACCESS token and that the user exists + is_active.
    """
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not an access token"
        )

    sub = payload.get("sub")
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token subject"
        )

    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject"
        )

    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is inactive")

    return user

def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """Lightweight helper if you only need the user id."""
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not an access token"
        )

    sub = payload.get("sub")
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token subject"
        )

    try:
        return int(sub)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject"
        )
>>>>>>> Stashed changes
