from sqlalchemy import Column, String, Float, Date, DateTime, ForeignKey, Enum, Boolean
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class PRStatus(str, enum.Enum):
    draft = "draft"
    submitted = "submitted"
    approved = "approved"
    converted_to_po = "converted_to_po"
    rejected = "rejected"


class PurchaseRequisition(Base, TenantMixin, TimestampMixin):
    """
    درخواست خرید - بخش ۳.۵ پرامت. خروجی مستقیم MRP Action (وقتی رهاسازی سفارش خرید
    تأیید می‌شود، یک PR ساخته می‌شود که Inventory Controller آن را به PO تبدیل می‌کند).
    این جدول، لایه‌ی گردش‌کار (Workflow) روی PurchaseOrderRelease موجود است.
    """

    __tablename__ = "purchase_requisitions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    source_release_id = Column(String(36), ForeignKey("purchase_order_releases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)

    quantity = Column(Float, nullable=False)
    needed_by_date = Column(Date, nullable=False)
    status = Column(Enum(PRStatus), default=PRStatus.draft, nullable=False)

    submitted_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    approved_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)

    organization = relationship("Organization")
    material = relationship("Material")


class POStatus(str, enum.Enum):
    open = "open"
    partially_received = "partially_received"
    received = "received"
    cancelled = "cancelled"


class PurchaseOrder(Base, TenantMixin, TimestampMixin):
    """سفارش خرید نهایی - بخش ۳.۵. با ردیابی OTIF (On-Time-In-Full)."""

    __tablename__ = "purchase_orders"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    requisition_id = Column(String(36), ForeignKey("purchase_requisitions.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_name = Column(String(255), nullable=True)

    quantity = Column(Float, nullable=False)
    order_date = Column(Date, nullable=False)
    expected_receipt_date = Column(Date, nullable=False)
    actual_receipt_date = Column(Date, nullable=True)

    status = Column(Enum(POStatus), default=POStatus.open, nullable=False)
    otif_flag = Column(Boolean, nullable=True)  # محاسبه‌شده هنگام دریافت: به‌موقع و کامل بود؟

    organization = relationship("Organization")
    material = relationship("Material")
