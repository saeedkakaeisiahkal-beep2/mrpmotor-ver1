from sqlalchemy import Column, String, Float, Integer, Boolean, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class LotSizingMethod(str, enum.Enum):
    """پنج روش کلاسیک Lot Sizing طبق استاندارد APICS - در سطح هر ماده قابل انتخاب است."""

    lot_for_lot = "L4L"           # دقیقاً به اندازه خالص نیاز سفارش بده
    fixed_order_qty = "FOQ"       # همیشه یک مقدار ثابت
    economic_order_qty = "EOQ"    # فرمول اقتصادی
    period_order_qty = "POQ"      # پوشش چند دوره را یکجا سفارش بده
    min_max = "MIN_MAX"           # بر اساس ROP تا سقف Max


class Material(Base, TenantMixin, TimestampMixin):
    """
    مستر دیتای مواد - معادل شیت «مستر_دیتا_مواد».
    هر ماده متعلق به یک organization است (organization_id از TenantMixin).
    """

    __tablename__ = "materials"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    code = Column(String(50), nullable=False, index=True)  # کد کالا - یکتا در سطح هر organization
    name = Column(String(255), nullable=False)
    unit = Column(String(20), nullable=True)  # واحد اندازه‌گیری

    lead_time_days = Column(Integer, default=0)
    safety_stock = Column(Float, default=0)          # می‌تواند دستی یا محاسبه‌شده با Z-Score باشد
    service_level_z = Column(Float, nullable=True)    # Z-Score برای محاسبه Safety Stock
    demand_std_dev = Column(Float, nullable=True)     # انحراف معیار تقاضا برای فرمول Safety Stock

    order_quantity_multiple = Column(Float, nullable=True)  # ضریب گرد کردن سفارش
    eoq = Column(Float, nullable=True)                # Economic Order Quantity محاسبه‌شده
    unit_cost = Column(Float, nullable=True)
    ordering_cost = Column(Float, nullable=True)
    holding_cost_rate = Column(Float, nullable=True)

    # --- Lot Sizing (بخش ۲.۳ پرامت Enterprise) ---
    lot_sizing_method = Column(Enum(LotSizingMethod), default=LotSizingMethod.lot_for_lot, nullable=False)
    fixed_lot_qty = Column(Float, nullable=True)         # برای FOQ
    min_order_qty = Column(Float, nullable=True)
    max_order_qty = Column(Float, nullable=True)          # برای Min-Max (سقف)
    period_order_periods = Column(Integer, nullable=True)  # برای POQ - چند دوره را یکجا پوشش بده

    # --- Multi-Level BOM Explosion (بخش ۲.۵) ---
    low_level_code = Column(Integer, default=0)  # پایین‌ترین سطحی که این ماده در کل ساختار BOM ظاهر می‌شود

    reorder_point = Column(Float, nullable=True)  # ROP صریح (اگر ست نشود، از داشبورد موجودی محاسبه می‌شود)

    is_purchased = Column(Boolean, default=True)   # خرید بیرونی
    is_manufactured = Column(Boolean, default=False)  # نیمه‌ساخته/تولید داخلی

    abc_class = Column(String(1), nullable=True)  # A/B/C - از ماژول طبقه‌بندی
    xyz_class = Column(String(1), nullable=True)  # X/Y/Z

    notes = Column(Text, nullable=True)

    organization = relationship("Organization")


class Product(Base, TenantMixin, TimestampMixin):
    """محصول نهایی/فروشی - معادل شیت «کالاها_مواد» برای اقلام محصول."""

    __tablename__ = "products"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    code = Column(String(50), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    unit = Column(String(20), nullable=True)
    lead_time_days = Column(Integer, default=0)
    production_line = Column(String(100), nullable=True)  # خط تولید - معادل شیت «نقشه_برنامه_روزانه»

    organization = relationship("Organization")


class BomLine(Base, TenantMixin, TimestampMixin):
    """
    خط BOM - معادل شیت «BOM_ریز».
    parent_product_id: محصول/نیمه‌ساخته والد
    material_id: قطعه/ماده مصرفی (می‌تواند به یک Material یا یک Product نیمه‌ساخته دیگر اشاره کند)
    """

    __tablename__ = "bom_lines"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    parent_product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=True, index=True)
    child_product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)

    quantity_per = Column(Float, nullable=False, default=1.0)  # مقدار مصرف به ازای هر واحد والد
    scrap_rate = Column(Float, default=0.0)  # درصد ضایعات

    organization = relationship("Organization")
    parent_product = relationship("Product", foreign_keys=[parent_product_id])
    material = relationship("Material", foreign_keys=[material_id])
    child_product = relationship("Product", foreign_keys=[child_product_id])
