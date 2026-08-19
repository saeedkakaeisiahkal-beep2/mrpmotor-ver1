from sqlalchemy import Column, String, Float, Integer, Boolean, Date, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class WorkCenter(Base, TenantMixin, TimestampMixin):
    """خط تولید/ایستگاه کاری - بخش ۳.۱ پرامت (جدول Routing/Work_Centers)."""

    __tablename__ = "work_centers"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    code = Column(String(50), nullable=False)
    name = Column(String(255), nullable=False)
    capacity_per_shift_hours = Column(Float, default=8.0)
    shifts_per_day = Column(Integer, default=1)
    efficiency_percent = Column(Float, default=100.0)
    is_bottleneck = Column(Boolean, default=False)

    organization = relationship("Organization")


class RoutingOperation(Base, TenantMixin, TimestampMixin):
    """توالی عملیات تولید یک محصول روی خطوط - بخش ۳.۱ (جدول Routing)."""

    __tablename__ = "routing_operations"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    work_center_id = Column(String(36), ForeignKey("work_centers.id"), nullable=False)
    operation_sequence = Column(Integer, nullable=False)

    setup_time_minutes = Column(Float, default=0)
    run_time_per_unit_minutes = Column(Float, default=0)
    queue_time_minutes = Column(Float, default=0)
    move_time_minutes = Column(Float, default=0)

    organization = relationship("Organization")
    product = relationship("Product")
    work_center = relationship("WorkCenter")


class WorkOrderStatus(str, enum.Enum):
    released = "released"
    in_progress = "in_progress"
    completed = "completed"
    closed = "closed"


class WorkOrder(Base, TenantMixin, TimestampMixin):
    """
    دستور تولید - بخش ۳.۴ پرامت. خروجی گردش کار Production Planner از تبدیل
    یک MRP Planned Order (planned_order_receipt در MrpResult) به یک سفارش قابل‌اجرا.
    """

    __tablename__ = "work_orders"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    source_mrp_result_id = Column(String(36), ForeignKey("mrp_results.id"), nullable=True)

    quantity = Column(Float, nullable=False)
    work_center_id = Column(String(36), ForeignKey("work_centers.id"), nullable=True)

    scheduled_start = Column(DateTime, nullable=True)
    scheduled_end = Column(DateTime, nullable=True)
    actual_start = Column(DateTime, nullable=True)
    actual_end = Column(DateTime, nullable=True)

    status = Column(Enum(WorkOrderStatus), default=WorkOrderStatus.released, nullable=False)
    yield_percent = Column(Float, nullable=True)
    scrap_qty = Column(Float, default=0)
    sequence_position = Column(Float, nullable=True)  # ترتیب روی خط تولید - برای Production Schedule Board (Gantt)

    created_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)

    organization = relationship("Organization")
    product = relationship("Product")
    work_center = relationship("WorkCenter")
