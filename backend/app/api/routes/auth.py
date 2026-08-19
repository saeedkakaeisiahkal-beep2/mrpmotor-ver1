from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_password, hash_password, create_access_token
from app.core.tenancy import get_current_user
from app.models.organization import User, Organization, UserRole, OrgStatus
from app.schemas.auth import Token, UserOut, OrgRegisterRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="ایمیل یا رمز عبور اشتباه است")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="حساب کاربری غیرفعال است")
    token = create_access_token({"sub": user.id, "org": user.organization_id, "role": user.role})
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        organization_id=current_user.organization_id,
        organization_name=current_user.organization.name if current_user.organization else None,
    )


@router.post("/register-organization", response_model=Token)
def register_organization(payload: OrgRegisterRequest, db: Session = Depends(get_db)):
    """
    نقطه ورود Multi-tenant: هر شرکت جدید (غیر از زرکام) از همینجا سازمان خودش را
    می‌سازد و به عنوان org_admin وارد می‌شود. داده‌های او از ابتدا با organization_id
    مجزا ذخیره می‌شود و هیچ تداخلی با سایر شرکت‌ها نخواهد داشت.
    """
    if db.query(Organization).filter(Organization.slug == payload.organization_slug).first():
        raise HTTPException(status_code=400, detail="این شناسه سازمانی قبلاً استفاده شده است")
    if db.query(User).filter(User.email == payload.admin_email).first():
        raise HTTPException(status_code=400, detail="این ایمیل قبلاً ثبت شده است")

    org = Organization(name=payload.organization_name, slug=payload.organization_slug, status=OrgStatus.trial)
    db.add(org)
    db.flush()

    admin = User(
        organization_id=org.id,
        email=payload.admin_email,
        full_name=payload.admin_full_name,
        hashed_password=hash_password(payload.admin_password),
        role=UserRole.mrp_controller,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    token = create_access_token({"sub": admin.id, "org": org.id, "role": admin.role})
    return Token(access_token=token)
