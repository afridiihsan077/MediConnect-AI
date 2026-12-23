"""Authentication routes: register, login, refresh."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password
from app.db.session import get_db
from app.models.audit import ACTION_LOGIN, ACTION_LOGIN_FAILED, ACTION_REGISTER, record_audit
from app.models.user import User, UserRole
from app.schemas.user import LoginRequest, RefreshRequest, TokenPair, UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    """Self-service registration. New accounts are always patients;

    any client-supplied role is ignored. Staff/doctor/admin accounts are
    created through seed or admin flows only.
    """
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.PATIENT,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit(db, ACTION_REGISTER, actor_user_id=user.id, entity_type="user", entity_id=user.id,
                 detail={"role": user.role.value if hasattr(user.role, "value") else str(user.role)})
    db.commit()
    return user


@router.post("/login", response_model=TokenPair)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.hashed_password):
        record_audit(db, ACTION_LOGIN_FAILED, actor_user_id=user.id if user else None,
                     detail={"email": payload.email})
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    record_audit(db, ACTION_LOGIN, actor_user_id=user.id, entity_type="user", entity_id=user.id, detail={"role": role})
    db.commit()
    return TokenPair(
        access_token=create_access_token(str(user.id), role),
        refresh_token=create_refresh_token(str(user.id), role),
    )


@router.post("/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest):
    claims = decode_token(payload.refresh_token)
    if claims is None or claims.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    subject = claims["sub"]
    role = claims["role"]
    return TokenPair(
        access_token=create_access_token(subject, role),
        refresh_token=create_refresh_token(subject, role),
    )


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user
