from sqlalchemy import Column, String, Float, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class ChangeoverMatrix(Base, TenantMixin, TimestampMixin):
    """
    ماتریس زمان تعویض (Changeover Time) بین دو SKU روی یک خط تولید - بخش ۳.۴ پرامت.
    در خطوط بسته‌بندی FMCG حیاتی است (مثلاً تعویض از طعم شکلاتی به وانیلی زمان‌بر است).
    هنگام توالی‌دهی Work Order ها روی یک خط (Production Schedule Board)، این زمان باید
    بین دو WO متوالی با محصول متفاوت لحاظ شود.
    """

    __tablename__ = "changeover_matrix"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    work_center_id = Column(String(36), ForeignKey("work_centers.id", ondelete="CASCADE"), nullable=False, index=True)
    from_product_id = Column(String(36), ForeignKey("products.id"), nullable=False)
    to_product_id = Column(String(36), ForeignKey("products.id"), nullable=False)
    changeover_time_minutes = Column(Float, nullable=False, default=0)

    organization = relationship("Organization")
    work_center = relationship("WorkCenter")
