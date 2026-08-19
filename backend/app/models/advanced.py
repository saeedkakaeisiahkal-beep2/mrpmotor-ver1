from sqlalchemy import Column, String, Float, Integer, Date, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class AbcXyzClassification(Base, TenantMixin, TimestampMixin):
    """
    طبقه‌بندی ABC/XYZ - معادل شیت «طبقه‌بندی_ABC_XYZ».
    ABC بر اساس ارزش مصرف تجمعی (Pareto)، XYZ بر اساس ضریب تغییرات تقاضا (CV).
    هر بار اجرا یک snapshot تاریخی نگه می‌دارد.
    """

    __tablename__ = "abc_xyz_classifications"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)

    calculated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    annual_usage_value = Column(Float, default=0)      # ارزش مصرف سالانه
    cumulative_percentage = Column(Float, nullable=True)  # درصد تجمعی برای ABC
    coefficient_of_variation = Column(Float, nullable=True)  # CV برای XYZ

    abc_class = Column(String(1), nullable=False)  # A, B, C
    xyz_class = Column(String(1), nullable=False)  # X, Y, Z
    combined_class = Column(String(2), nullable=True)  # مثلا "AX", "CZ" - برای اولویت‌بندی سیاست موجودی

    organization = relationship("Organization")
    material = relationship("Material")


class PeggingRecord(Base, TenantMixin, TimestampMixin):
    """
    ردیابی منشا تقاضا - معادل شیت «Pegging_ردیابی_تقاضا».
    مشخص می‌کند نیاز به یک ماده/قطعه در یک دوره از کدام محصول والد (MPS) و کدام سطح BOM ناشی شده.
    """

    __tablename__ = "pegging_records"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)

    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=True, index=True)
    child_product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)

    source_product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    source_mps_id = Column(String(36), ForeignKey("mps_entries.id", ondelete="SET NULL"), nullable=True)
    bom_level = Column(Integer, default=1)  # سطح در انفجار BOM (۱=مستقیم، بیشتر=غیرمستقیم)

    period_id = Column(String(36), ForeignKey("planning_horizons.id"), nullable=False, index=True)
    quantity_required = Column(Float, default=0)  # سهم این منشا از کل نیاز خالص در آن دوره

    organization = relationship("Organization")
    material = relationship("Material", foreign_keys=[material_id])
    child_product = relationship("Product", foreign_keys=[child_product_id])
    source_product = relationship("Product", foreign_keys=[source_product_id])


class PurchaseOrderRelease(Base, TenantMixin, TimestampMixin):
    """
    رهاسازی سفارش خرید - معادل شیت «رهاسازی_سفارش_خرید».
    خروجی نهایی و قابل‌اقدام موتور MRP: چه چیزی، چه مقدار، چه زمانی باید سفارش داده شود.
    """

    __tablename__ = "purchase_order_releases"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)

    release_date = Column(Date, nullable=False)   # تاریخ لازم برای رهاسازی سفارش (due_date - lead_time)
    due_date = Column(Date, nullable=False)       # تاریخ نیاز/تحویل
    recommended_quantity = Column(Float, nullable=False, default=0)

    status = Column(String(20), default="pending")  # pending | approved | sent_to_supplier | received | cancelled
    approved_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)

    organization = relationship("Organization")
    material = relationship("Material")


class RescheduleRecommendation(Base, TenantMixin, TimestampMixin):
    """
    توصیه Reschedule برای سفارشات باز - معادل شیت «Reschedule_توصیه_سفارشات_باز».
    مقایسه due_date فعلی سفارش باز با نیاز واقعی محاسبه‌شده و پیشنهاد جلو/عقب انداختن.
    """

    __tablename__ = "reschedule_recommendations"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    incoming_order_id = Column(String(36), ForeignKey("incoming_orders.id", ondelete="CASCADE"), nullable=False, index=True)

    current_due_date = Column(Date, nullable=False)
    recommended_due_date = Column(Date, nullable=False)
    action = Column(String(20), nullable=False)  # expedite (جلو انداختن) | postpone (عقب انداختن) | cancel
    days_delta = Column(Integer, default=0)  # مثبت = عقب‌انداختن، منفی = جلوانداختن
    reason = Column(Text, nullable=True)

    is_applied = Column(Integer, default=0)

    organization = relationship("Organization")
    incoming_order = relationship("IncomingOrder")
