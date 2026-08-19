from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.core.database import Base
from app.models.base import gen_uuid, TenantMixin


class Notification(Base, TenantMixin):
    """
    اعلان خودکار - بخش ۴ پرامت. زمانی ساخته می‌شود که:
    - Action Message جدید (Expedite/Cancel) ایجاد شود
    - موجودی زیر Safety Stock برود
    - یک PO از موعد دریافت عقب بیفتد (OTIF Breach)
    - Work Center اورلود شود (Capacity > 100%)
    - Shelf-life یک بچ به آستانه بحرانی برسد
    این جدول به‌عنوان صف داخلی عمل می‌کند؛ ارسال واقعی به Email/Slack (اختیاری،
    بخش ۶) از طریق webhook خارجی که در Parameter سازمان تنظیم می‌شود انجام می‌گیرد.
    """

    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    category = Column(String(50), nullable=False)  # expedite | cancel | below_safety_stock | otif_breach | overload | shelf_life_critical
    severity = Column(String(20), default="warning")  # info | warning | critical
    message = Column(Text, nullable=False)
    entity_type = Column(String(50), nullable=True)
    entity_id = Column(String(36), nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    organization = relationship("Organization")


def create_notification(db, org_id: str, category: str, severity: str, message: str,
                         entity_type: str | None = None, entity_id: str | None = None) -> Notification:
    n = Notification(
        organization_id=org_id, category=category, severity=severity, message=message,
        entity_type=entity_type, entity_id=entity_id,
    )
    db.add(n)
    return n
