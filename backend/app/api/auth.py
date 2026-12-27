from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.rate_limit import SlidingWindowRateLimiter, get_client_ip
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.user import Role, User
from app.schemas.auth import (
    TokenResponse,
    UserLogin,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

login_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.LOGIN_RATE_LIMIT_MAX,
    window_seconds=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
)
register_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.REGISTER_RATE_LIMIT_MAX,
    window_seconds=settings.REGISTER_RATE_LIMIT_WINDOW_SECONDS,
)


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        organization=user.organization,
        job_title=user.job_title,
        role=user.role.name if user.role else "user",
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(request: Request, payload: UserRegister, db: Session = Depends(get_db)):
    register_rate_limiter.check(f"register:{get_client_ip(request)}")
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )
    role = db.query(Role).filter_by(name="user").first()
    if not role:
        role = Role(name="user", description="General user")
        db.add(role)
        db.flush()

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
        organization=payload.organization.strip() if payload.organization else None,
        job_title=payload.job_title.strip() if payload.job_title else None,
        role_id=role.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).first()

    token = create_access_token(subject=str(user.id), role=user.role.name)
    return TokenResponse(access_token=token, user=_to_user_response(user))


@router.post("/login", response_model=TokenResponse)
def login(request: Request, payload: UserLogin, db: Session = Depends(get_db)):
    login_rate_limiter.check(f"login:{get_client_ip(request)}")
    email = payload.email.lower().strip()
    user = db.query(User).options(joinedload(User.role)).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )
    token = create_access_token(subject=str(user.id), role=user.role.name)
    return TokenResponse(access_token=token, user=_to_user_response(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_user_response(current_user)


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.organization is not None:
        current_user.organization = payload.organization.strip() or None
    if payload.job_title is not None:
        current_user.job_title = payload.job_title.strip() or None
    db.commit()
    db.refresh(current_user)
    return _to_user_response(current_user)
