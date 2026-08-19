import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.orm import declared_attr


def gen_uuid() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    """created_at / updated_at خودکار برای همه جدول‌ها"""

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class TenantMixin:
    """
    این Mixin روی همه جدول‌های داده‌ای (Material, Product, BOM, MPS, ...) اعمال می‌شود
    تا هر رکورد به یک Organization متصل باشد و جداسازی کامل داده بین شرکت‌ها تضمین شود.
    فیلتر خودکار روی این ستون در query‌ها (از طریق app.core.tenancy) اعمال می‌شود.
    """

    @declared_attr
    def organization_id(cls):
        return Column(
            String(36),
            ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
