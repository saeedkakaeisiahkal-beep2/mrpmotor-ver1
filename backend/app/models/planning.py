from sqlalchemy import Column, String, Float, Integer, Date, ForeignKey, Text
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class PlanningHorizon(Base, TenantMixin, TimestampMixin):
    """افق زمانی برنامه‌ریزی هر سازمان - ماه‌های تقویمی MRP ماهانه غلتان."""

    __tablename__ = "planning_horizons"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    period_label = Column(String(20), nullable=False)  # مثلا "1403-07"
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    sequence = Column(Integer, nullable=False)  # ترتیب ماه در افق برنامه‌ریزی

    organization = relationship("Organization")


class MpsEntry(Base, TenantMixin, TimestampMixin):
    """برنامه اصلی تولید - معادل شیت «MPS_ماهانه» / «MPS_نیمه‌ساخته»."""

    __tablename__ = "mps_entries"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    period_id = Column(String(36), ForeignKey("planning_horizons.id", ondelete="CASCADE"), nullable=False, index=True)

    planned_quantity = Column(Float, nullable=False, default=0)
    is_semi_finished = Column(Integer, default=0)  # 0/1 معادل MPS نیمه‌ساخته

    organization = relationship("Organization")
    product = relationship("Product")
    period = relationship("PlanningHorizon")


class InventoryIntake(Base, TenantMixin, TimestampMixin):
    """موجودی اولیه/ورودی - معادل شیت «ورود_موجودی»."""

    __tablename__ = "inventory_intakes"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)
    warehouse_id = Column(String(36), ForeignKey("warehouses.id"), nullable=True, index=True)  # خالی = انبار پیش‌فرض

    row_number = Column(Integer, nullable=True)  # شماره ردیف مبدأ در اکسل - برای تناظر هنگام import
    on_hand_quantity = Column(Float, nullable=False, default=0)
    snapshot_date = Column(Date, nullable=True)

    organization = relationship("Organization")
    material = relationship("Material")
    product = relationship("Product")


class IncomingOrder(Base, TenantMixin, TimestampMixin):
    """سفارشات در راه (خرید/تولید باز) - معادل شیت «سفارشات_راه»."""

    __tablename__ = "incoming_orders"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)

    order_type = Column(String(20), default="purchase")  # purchase | production
    order_reference = Column(String(100), nullable=True)
    quantity = Column(Float, nullable=False, default=0)
    due_date = Column(Date, nullable=True)
    status = Column(String(20), default="open")  # open | closed | cancelled

    organization = relationship("Organization")
    material = relationship("Material")
    product = relationship("Product")


class Parameter(Base, TenantMixin, TimestampMixin):
    """پارامترهای قابل تنظیم هر سازمان - معادل شیت «پارامترها» (سطح سرویس هدف، افق برنامه‌ریزی، و ...)."""

    __tablename__ = "parameters"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    key = Column(String(100), nullable=False, index=True)
    value = Column(Text, nullable=True)
    description = Column(Text, nullable=True)

    organization = relationship("Organization")
