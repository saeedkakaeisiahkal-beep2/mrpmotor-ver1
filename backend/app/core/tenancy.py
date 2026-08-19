"""
هسته Multi-tenancy.

قانون طلایی این پروژه: **هیچ Query ای روی جدول‌های داده‌ای نباید بدون فیلتر organization_id
اجرا شود.** به همین دلیل تمام route های API به‌جای db.query(Model) مستقیم، از تابع
`tenant_scoped` یا `get_current_org_id` در این فایل استفاده می‌کنند تا فراموش کردن فیلتر
در یک endpoint جدید، به نشتی داده بین شرکت‌ها منجر نشود.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy import Select

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.organization import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="اعتبار ورود نامعتبر است",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if user is None:
        raise credentials_exception
    return user


def get_current_org_id(current_user: User = Depends(get_current_user)) -> str:
    """
    شناسه سازمان کاربر جاری - این مقدار در همه‌ی endpoint های داده‌ای برای فیلتر اجباری استفاده می‌شود.
    super_admin مستثناست و باید صراحتاً org_id را در query param بدهد (در دسترسی پشتیبانی).
    """
    if current_user.role == UserRole.super_admin:
        raise HTTPException(
            status_code=400,
            detail="کاربر super_admin باید organization_id را صراحتاً مشخص کند",
        )
    if not current_user.organization_id:
        raise HTTPException(status_code=400, detail="کاربر به هیچ سازمانی متصل نیست")
    return current_user.organization_id


def require_role(*allowed_roles: UserRole):
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role == UserRole.super_admin:
            return current_user
        if current_user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="دسترسی کافی برای این عملیات ندارید")
        return current_user

    return dependency


def tenant_scoped(query: Select, model, org_id: str):
    """یک SQLAlchemy query را به organization_id جاری محدود می‌کند."""
    return query.filter(model.organization_id == org_id)
