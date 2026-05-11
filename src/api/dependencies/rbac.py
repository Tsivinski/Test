"""RBAC (Role-Based Access Control) dependencies."""
from fastapi import Depends, HTTPException, status
from typing import List
from src.models import User
from src.models.enums import UserRole
from .auth import get_current_user


def require_role(allowed_roles: List[str]):
    """
    Фабрика для создания dependency проверки роли.
    
    Args:
        allowed_roles: Список разрешенных ролей
        
    Returns:
        Dependency функция
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {allowed_roles}"
            )
        return current_user
    return role_checker


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Dependency для проверки роли admin."""
    if current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Admin role required"
        )
    return current_user


def require_vip_or_admin(current_user: User = Depends(get_current_user)) -> User:
    """Dependency для проверки роли vip или admin."""
    if current_user.role not in [UserRole.VIP.value, UserRole.ADMIN.value]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. VIP or Admin role required"
        )
    return current_user


def require_user_or_above(current_user: User = Depends(get_current_user)) -> User:
    """Dependency для проверки что пользователь авторизован (любая роль)."""
    # get_current_user уже проверяет авторизацию
    return current_user

