from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import EmailStr
from .. import schemas, models
from ..database import get_db
from ..auth import hash_password, verify_password, create_access_token, create_refresh_token, decode_token, revoke_refresh_token_by_jti, revoke_all_refresh_tokens_for_user
from ..deps import get_current_user
from datetime import datetime, timezone
from passlib.context import CryptContext    

router = APIRouter(prefix="/auth", tags=["auth"])


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
def hash_password(password: str) -> str:
    """Hashes a plain password using bcrypt."""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against its hashed version."""
    return pwd_context.verify(plain_password, hashed_password)

@router.post("/signup", response_model=schemas.UserOut, status_code=201)
def signup(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    # normalize inputs
    email = str(payload.email).lower()
    name = payload.name.strip()  # <-- ensure not empty/whitespace

    # guard against duplicates
    exists = db.query(models.User).filter(models.User.email == email).first()
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = models.User(
        email=email,
        name=name,                           # <-- set it!
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return user



@router.post("/login", response_model=schemas.TokenPair)
def login(payload: schemas.LoginIn, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == str(payload.email).lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    access = create_access_token(str(user.id))
    refresh = create_refresh_token(user.id, db)
    return {"access_token": access, "refresh_token": refresh}


@router.post("/refresh", response_model=schemas.TokenPair)
def refresh(payload: schemas.RefreshIn, db: Session = Depends(get_db)):
# Verify refresh token
    try:
        data = decode_token(payload.refresh_token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")


    if data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Wrong token type")

    user_id = int(data.get("sub"))
    jti = data.get("jti")


# Ensure it exists, not revoked, and not expired
    row = db.query(models.RefreshToken).filter(models.RefreshToken.jti == jti).first()
    if not row or row.revoked or row.user_id != user_id or row.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Refresh token no longer valid")


    # Rotate: revoke old + issue new pair
    row.revoked = True
    db.add(row)
    db.commit()


    access = create_access_token(str(user_id))
    refresh = create_refresh_token(user_id, db)
    return {"access_token": access, "refresh_token": refresh}


@router.post("/logout")
def logout(payload: schemas.LogoutIn, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.all_devices:
        count = revoke_all_refresh_tokens_for_user(current_user.id, db)
        return {"detail": f"Logged out from {count} device(s)"}

    if not payload.refresh_token:
        raise HTTPException(status_code=400, detail="Provide refresh_token or set all_devices=true")


# Revoke the provided refresh token only
    try:
        data = decode_token(payload.refresh_token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")


    if data.get("type") != "refresh" or int(data.get("sub")) != current_user.id:
        raise HTTPException(status_code=401, detail="Refresh token does not belong to this user")


    revoke_refresh_token_by_jti(data.get("jti"), db)
    return {"detail": "Logged out from this device"}


@router.get("/me", response_model=schemas.UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user