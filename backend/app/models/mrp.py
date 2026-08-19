from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class MrpRun(Base, TenantMixin, TimestampMixin):
    """هر اجرای موتور MRP - معادل یک بار محاسبه کل شیت «MRP_ماهانه»."""

    __tablename__ = "mrp_runs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    triggered_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    finished_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="running")  # running | success | failed
    duration_seconds = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)

    organization = relationship("Organization")
    results = relationship("MrpResult", back_populates="run", cascade="all, delete-orphan")


class MrpResult(Base, TenantMixin, TimestampMixin):
    """
    نتیجه Netting ماهانه غلتان برای هر (کالا × دوره) - معادل ردیف‌های شیت «MRP_ماهانه».
    شامل ناخالص نیاز، موجودی قابل‌دسترس، سفارشات برنامه‌ریزی‌شده و رهاسازی برنامه‌ریزی‌شده.
    """

    __tablename__ = "mrp_results"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)
    period_id = Column(String(36), ForeignKey("planning_horizons.id", ondelete="CASCADE"), nullable=False, index=True)

    gross_requirement = Column(Float, default=0)      # ناخالص نیاز
    scheduled_receipts = Column(Float, default=0)     # دریافت‌های زمان‌بندی‌شده (سفارشات باز)
    projected_on_hand = Column(Float, default=0)       # موجودی قابل‌دسترس پیش‌بینی‌شده
    net_requirement = Column(Float, default=0)         # خالص نیاز
    planned_order_receipt = Column(Float, default=0)   # سفارش برنامه‌ریزی‌شده (دریافت)
    planned_order_release = Column(Float, default=0)   # رهاسازی سفارش برنامه‌ریزی‌شده

    coverage_status = Column(String(20), nullable=True)  # ok | shortage | excess - برای ویجت «ضربان پوشش»

    # --- Action Message (بخش ۲.۷ پرامت Enterprise) ---
    action_code = Column(String(20), nullable=True)  # new_order | reschedule_in | reschedule_out | cancel | expedite | de_expedite

    organization = relationship("Organization")
    run = relationship("MrpRun", back_populates="results")
    material = relationship("Material")
    product = relationship("Product")
    period = relationship("PlanningHorizon")


class ExceptionMessage(Base, TenantMixin, TimestampMixin):
    """پیام‌های استثنا - معادل شیت «Exception_پیام‌های_استثنا»."""

    __tablename__ = "exception_messages"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=True, index=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)

    severity = Column(String(20), default="warning")  # info | warning | critical
    category = Column(String(50), nullable=True)  # shortage | late_order | excess | reschedule_in | reschedule_out
    message = Column(Text, nullable=False)
    period_id = Column(String(36), ForeignKey("planning_horizons.id"), nullable=True)
    is_resolved = Column(Integer, default=0)

    organization = relationship("Organization")
    material = relationship("Material")
    product = relationship("Product")
