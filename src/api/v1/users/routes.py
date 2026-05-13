"""Users API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.models import Company, User
from src.models.enums import UserRole
from src.utils.password import hash_password
from src.api.dependencies.auth import get_current_user
from src.api.dependencies.rbac import require_admin
from src.api.exceptions import NotFoundError, AuthorizationError
from src.api.pagination import PaginationParams, PaginatedResponse, paginate_query
from .schemas import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserListResponse,
    UserAdminUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])

_ALLOWED_ROLES = {UserRole.USER.value, UserRole.VIP.value, UserRole.ADMIN.value}


def _ensure_telegram_unique(
    db: Session, telegram_id: int | None, exclude_user_id: int
) -> None:
    if telegram_id is None:
        return
    exists = (
        db.query(User)
        .filter(User.telegram_id == telegram_id, User.id != exclude_user_id)
        .first()
    )
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Этот Telegram ID уже привязан к другому пользователю",
        )


def _ensure_email_unique(db: Session, email: str | None, exclude_user_id: int) -> None:
    if not email:
        return
    exists = (
        db.query(User)
        .filter(User.email == email, User.id != exclude_user_id)
        .first()
    )
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email уже зарегистрирован",
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Профиль текущего пользователя."""
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Обновление своего профиля. Поле role — только для администратора."""
    update_data = user_data.dict(exclude_unset=True)

    if "role" in update_data:
        if current_user.role != UserRole.ADMIN.value:
            update_data.pop("role")
        elif update_data["role"] not in _ALLOWED_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Недопустимая роль",
            )

    if "telegram_id" in update_data:
        _ensure_telegram_unique(db, update_data["telegram_id"], current_user.id)

    for field, value in update_data.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return current_user


@router.get("", response_model=PaginatedResponse[UserListResponse])
async def list_users(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Список пользователей (админ)."""
    query = db.query(User).order_by(User.created_at.desc())
    return paginate_query(query, pagination, db)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user_admin(
    user_data: UserCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Создание пользователя администратором."""
    if user_data.role not in _ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Недопустимая роль",
        )
    company = db.query(Company).filter(Company.id == user_data.company_id).first()
    if not company:
        raise NotFoundError("Company", user_data.company_id)
    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email уже зарегистрирован",
        )

    if user_data.telegram_id is not None:
        _ensure_telegram_unique(db, user_data.telegram_id, exclude_user_id=-1)

    user = User(
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        phone=user_data.phone,
        company_id=user_data.company_id,
        role=user_data.role,
        is_active=True,
        email_verified=False,
        telegram_id=user_data.telegram_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Пользователь по ID (админ)."""
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise NotFoundError("User", user_id)

    return user


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_data: UserAdminUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Обновление пользователя (админ)."""
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise NotFoundError("User", user_id)

    update_data = user_data.dict(exclude_unset=True)

    if "role" in update_data and update_data["role"] not in _ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Недопустимая роль",
        )

    if "company_id" in update_data:
        cid = update_data["company_id"]
        if cid is not None:
            company = db.query(Company).filter(Company.id == cid).first()
            if not company:
                raise NotFoundError("Company", cid)

    if "telegram_id" in update_data:
        _ensure_telegram_unique(db, update_data["telegram_id"], user.id)
    if "email" in update_data:
        _ensure_email_unique(db, update_data["email"], user.id)

    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    return user


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Удаление пользователя (админ)."""
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise NotFoundError("User", user_id)

    if user.id == current_user.id:
        raise AuthorizationError("Cannot delete yourself")

    db.delete(user)
    db.commit()

    return {"message": "User deleted successfully"}
