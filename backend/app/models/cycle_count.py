from sqlalchemy import Column, String, Float, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class CycleCount(Base, TenantMixin, TimestampMixin):
    """
    شمارش دوره‌ای موجودی - بخش ۳.۵ پرامت. تناوب بر اساس کلاس ABC:
    A هر ماه، B هر فصل، C سالی یک‌بار (سیاست استاندارد صنعت).
    """

    __tablename__ = "cycle_counts"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)

    count_date = Column(Date, nullable=False)
    system_qty = Column(Float, nullable=False)
    counted_qty = Column(Float, nullable=True)  # خالی تا زمانی که شمارش فیزیکی انجام شود
    variance_percent = Column(Float, nullable=True)

    adjustment_approved_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    adjustment_approved_at = Column(DateTime, nullable=True)
    is_adjusted = Column(String(10), default="pending")  # pending | approved | rejected

    organization = relationship("Organization")
    material = relationship("Material")


CYCLE_COUNT_FREQUENCY_DAYS = {"A": 30, "B": 90, "C": 365}
