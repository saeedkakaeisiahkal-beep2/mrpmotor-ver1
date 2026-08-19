from sqlalchemy import Column, String, Float, Date, ForeignKey, Enum
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class SOStatus(str, enum.Enum):
    open = "open"
    confirmed = "confirmed"
    shipped = "shipped"
    cancelled = "cancelled"


class SalesOrder(Base, TenantMixin, TimestampMixin):
    """سفارش فروش مشتری - بخش ۳.۲ پرامت. منشا اصلی Independent Demand (در کنار Forecast)."""

    __tablename__ = "sales_orders"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    customer_name = Column(String(255), nullable=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    order_quantity = Column(Float, nullable=False)
    requested_date = Column(Date, nullable=False)
    confirmed_date = Column(Date, nullable=True)
    priority = Column(String(20), default="normal")  # low | normal | high | urgent
    status = Column(Enum(SOStatus), default=SOStatus.open, nullable=False)

    organization = relationship("Organization")
    product = relationship("Product")


class DemandForecast(Base, TenantMixin, TimestampMixin):
    """پیش‌بینی تقاضا - بخش ۳.۲ پرامت. با دقت قابل‌ردیابی (Forecast Accuracy/MAPE)."""

    __tablename__ = "demand_forecasts"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    period_id = Column(String(36), ForeignKey("planning_horizons.id", ondelete="CASCADE"), nullable=False, index=True)

    forecast_qty = Column(Float, nullable=False)
    forecast_source = Column(String(30), default="statistical")  # statistical | sales_input | consensus_sop
    actual_qty = Column(Float, nullable=True)  # برای محاسبه‌ی دقت پس از پایان دوره

    organization = relationship("Organization")
    product = relationship("Product")
    period = relationship("PlanningHorizon")
