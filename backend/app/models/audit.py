from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.core.database import Base
from app.models.base import gen_uuid, TenantMixin


class AuditLog(Base, TenantMixin):
    """
    ردیابی تغییرات (Audit Trail) - الزام RBAC: چه کسی، چه زمانی، چه چیزی را تغییر داد.
    روی عملیات حساس (تأیید سفارش، Firm کردن Planned Order، تغییر پارامتر، تغییر وضعیت
    Work Order/PR/PO) ثبت می‌شود. append-only - هرگز ویرایش یا حذف نمی‌شود.
    """

    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)          # مثلا "approve_purchase_release", "firm_planned_order"
    entity_type = Column(String(50), nullable=False)      # مثلا "PurchaseOrderRelease", "WorkOrder"
    entity_id = Column(String(36), nullable=False, index=True)
    before_value = Column(Text, nullable=True)             # JSON قبل از تغییر
    after_value = Column(Text, nullable=True)               # JSON بعد از تغییر
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    organization = relationship("Organization")
    user = relationship("User")


def record_audit(db, org_id: str, user_id: str | None, action: str, entity_type: str, entity_id: str,
                  before_value: str | None = None, after_value: str | None = None, note: str | None = None) -> None:
    """تابع کمکی برای ثبت سریع یک رکورد Audit از هر جای برنامه."""
    db.add(
        AuditLog(
            organization_id=org_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_value=before_value,
            after_value=after_value,
            note=note,
        )
    )
