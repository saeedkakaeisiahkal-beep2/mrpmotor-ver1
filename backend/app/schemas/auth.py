from pydantic import BaseModel, EmailStr


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str | None = None
    role: str
    organization_id: str | None = None
    organization_name: str | None = None

    class Config:
        from_attributes = True


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class OrgRegisterRequest(BaseModel):
    """ثبت‌نام یک شرکت جدید (Multi-tenant onboarding) به همراه کاربر ادمین اول."""

    organization_name: str
    organization_slug: str
    admin_email: EmailStr
    admin_password: str
    admin_full_name: str | None = None
