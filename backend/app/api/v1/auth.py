from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_ip_factory
from ...core.security import (
        create_access_token,
        create_refresh_token,
        decode_token,
        hash_password,
        verify_password,
)
from ...database import get_db
from ...models import User
from ...schemas.auth import RefreshRequest, Token, UserCreate, UserLogin, UserOut
from ...services.audit import log_action
from ..deps import get_current_user, bearer_scheme, require_roles

router = APIRouter(prefix="/auth", tags=["auth"])

# Pre-auth endpoints cannot use user-scoped limits (no token yet), so they are
# rate-limited per client IP. These budgets are deliberately tighter than the
# authenticated routes: login/register/refresh are the brute-force surface.
_register_dep = Depends(rate_limit_ip_factory(settings.REGISTER_RATE_LIMIT_PER_MINUTE, "register"))
_login_dep = Depends(rate_limit_ip_factory(settings.LOGIN_RATE_LIMIT_PER_MINUTE, "login"))
_refresh_dep = Depends(rate_limit_ip_factory(settings.REFRESH_RATE_LIMIT_PER_MINUTE, "refresh"))


def _user_out(u: User) -> UserOut:
        return UserOut.model_validate(u)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             dependencies=[_register_dep])
def register(payload: UserCreate, db: Session = Depends(get_db)):
        existing = db.query(User).filter(User.email == payload.email.lower()).first()
        if existing:
                raise HTTPException(status_code=409, detail="Email already registered")
        user = User(
                email=payload.email.lower(),
                full_name=payload.full_name,
                hashed_password=hash_password(payload.password),
                role="user",  # registrations always start as plain users
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        log_action(db, user, "auth.register", "user", user.id)
        return _user_out(user)


@router.post("/login", response_model=Token, dependencies=[_login_dep])
def login(payload: UserLogin, db: Session = Depends(get_db)):
        user = db.query(User).filter(User.email == payload.email.lower()).first()
        if not user or not verify_password(payload.password, user.hashed_password):
                raise HTTPException(status_code=401, detail="Invalid credentials")
        if not user.is_active:
                raise HTTPException(status_code=403, detail="Account disabled")
        access = create_access_token(user.id)
        refresh = create_refresh_token(user.id)
        log_action(db, user, "auth.login", "user", user.id)
        return Token(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=Token, dependencies=[_refresh_dep])
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
        data = decode_token(payload.refresh_token, expected_type="refresh")
        if data is None:
                raise HTTPException(status_code=401, detail="Invalid refresh token")
        user = db.get(User, data.get("sub"))
        if user is None or not user.is_active:
                raise HTTPException(status_code=401, detail="Invalid user")
        access = create_access_token(user.id)
        refresh = create_refresh_token(user.id)
        return Token(access_token=access, refresh_token=refresh)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
        return _user_out(user)


# Admin-only helper to create users with a role (used by frontend admin page)
@router.post("/create-user", response_model=UserOut)
def create_user(payload: UserCreate, admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
        if payload.role not in {"admin", "reviewer", "user"}:
                raise HTTPException(status_code=422, detail="Invalid role")
        existing = db.query(User).filter(User.email == payload.email.lower()).first()
        if existing:
                raise HTTPException(status_code=409, detail="Email already registered")
        user = User(
                email=payload.email.lower(),
                full_name=payload.full_name,
                hashed_password=hash_password(payload.password),
                role=payload.role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        log_action(db, admin, "admin.create_user", "user", user.id, {"role": user.role})
        return _user_out(user)