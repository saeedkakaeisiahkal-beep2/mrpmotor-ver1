from sqlalchemy import Column, String, Float, Boolean, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class Plant(Base, TenantMixin, TimestampMixin):
    """سایت تولید - بخش ۳.۱ پرامت (Multi-Plant از پایه، نه اضافه بعدی)."""

    __tablename__ = "plants"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    code = Column(String(50), nullable=False)
    name = Column(String(255), nullable=False)
    is_default = Column(Boolean, default=False)

    organization = relationship("Organization")


class Warehouse(Base, TenantMixin, TimestampMixin):
    """انبار - بخش ۳.۱ پرامت. هر انبار به یک Plant متصل است (چند انبار در هر سایت ممکن است)."""

    __tablename__ = "warehouses"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    plant_id = Column(String(36), ForeignKey("plants.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(50), nullable=False)
    name = Column(String(255), nullable=False)
    location_type = Column(String(30), default="raw_material")  # raw_material | wip | finished_good | quarantine
    is_default = Column(Boolean, default=False)

    organization = relationship("Organization")
    plant = relationship("Plant")


class WarehouseTransfer(Base, TenantMixin, TimestampMixin):
    """انتقال بین انبارها - برای محاسبه Transit Time در Lead Time Offsetting (بخش ۲.۴)."""

    __tablename__ = "warehouse_transfers"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    from_warehouse_id = Column(String(36), ForeignKey("warehouses.id"), nullable=False)
    to_warehouse_id = Column(String(36), ForeignKey("warehouses.id"), nullable=False)
    material_id = Column(String(36), ForeignKey("materials.id"), nullable=True)
    quantity = Column(Float, nullable=False)
    transfer_lead_time_days = Column(Float, default=0)

    organization = relationship("Organization")
