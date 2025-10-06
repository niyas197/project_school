from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from passlib.context import CryptContext
from uuid import uuid4
from sqlalchemy.orm import Session
from .config import settings
from . import models


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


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