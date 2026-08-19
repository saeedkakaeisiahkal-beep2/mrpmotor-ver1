from sqlalchemy import Column, String, Float, Date, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class BatchLot(Base, TenantMixin, TimestampMixin):
    """
    بچ/لات - بخش ۳.۵ پرامت (الزام کیفی FMCG برای Recall Management).
    هر دریافت مواد اولیه یا هر تولید محصول یک Lot_No می‌گیرد که در طول زنجیره ردیابی می‌شود.
    """

    __tablename__ = "batch_lots"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    lot_number = Column(String(100), nullable=False, index=True)
    material_id = Column(String(36), ForeignKey("materials.id"), nullable=True)
    product_id = Column(String(36), ForeignKey("products.id"), nullable=True)

    quantity = Column(Float, nullable=False)
    source_po_id = Column(String(36), ForeignKey("purchase_orders.id"), nullable=True)         # اگر از خرید آمده
    source_work_order_id = Column(String(36), ForeignKey("work_orders.id"), nullable=True)       # اگر از تولید آمده

    received_date = Column(Date, nullable=True)
    expiry_date = Column(Date, nullable=True)

    organization = relationship("Organization")
    material = relationship("Material")
    product = relationship("Product")


class BatchConsumption(Base, TenantMixin, TimestampMixin):
    """
    مصرف یک بچ مواد اولیه در تولید یک بچ محصول - رکورد اصلی زنجیره‌ی ردیابی
    (Genealogy) که Recall Management را ممکن می‌کند: «اگر بچ X ماده اولیه مشکل داشت،
    کدام بچ‌های محصول نهایی آلوده‌اند؟»
    """

    __tablename__ = "batch_consumptions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    consumed_batch_id = Column(String(36), ForeignKey("batch_lots.id"), nullable=False, index=True)   # بچ ماده اولیه
    produced_batch_id = Column(String(36), ForeignKey("batch_lots.id"), nullable=False, index=True)   # بچ محصول تولیدشده
    work_order_id = Column(String(36), ForeignKey("work_orders.id"), nullable=True)
    quantity_consumed = Column(Float, nullable=False)

    organization = relationship("Organization")
