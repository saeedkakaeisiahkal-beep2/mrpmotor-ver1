from sqlalchemy import Column, String, Boolean, ForeignKey, Enum
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin


class OrgStatus(str, enum.Enum):
    active = "active"
    trial = "trial"
    suspended = "suspended"


class Organization(Base, TimestampMixin):
    """
    شرکت/سازمان - ریشه‌ی معماری Multi-tenant.
    هر مشتری جدید (غیر از زرکام) یک رکورد Organization می‌گیرد و همه‌ی
    داده‌های او (مواد، محصولات، BOM، MPS و ...) از طریق organization_id
    از بقیه شرکت‌ها ایزوله می‌شود.
    """

    __tablename__ = "organizations"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False, index=True)  # برای subdomain/URL
    status = Column(Enum(OrgStatus), default=OrgStatus.trial, nullable=False)

    # تنظیمات اختصاصی هر شرکت (واحد پول، افق برنامه‌ریزی پیش‌فرض، و ...) به صورت JSON آزاد
    settings_json = Column(String, nullable=True)

    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")


class UserRole(str, enum.Enum):
    """
    سه نقش دقیقاً مطابق پرامت Enterprise MRP:
    - mrp_controller: مالک کامل موتور MRP، راه‌اندازی پارامترها، اجرای Run، تأیید نهایی
    - production_planner: تبدیل Planned Order به Work Order، زمان‌بندی تولید، CRP
    - inventory_controller: کنترل موجودی، PR→PO، Cycle Count، ردیابی OTIF
    - super_admin: مدیر پلتفرم (پشتیبانی چند-سازمانی) - خارج از نقش‌های عملیاتی بالا
    """

    mrp_controller = "mrp_controller"
    production_planner = "production_planner"
    inventory_controller = "inventory_controller"
    super_admin = "super_admin"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    organization_id = Column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )  # nullable برای super_admin که به هیچ سازمانی محدود نیست

    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.production_planner, nullable=False)
    is_active = Column(Boolean, default=True)

    organization = relationship("Organization", back_populates="users")
