from sqlalchemy import Column, String, Float, Date, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class InventoryStatusSnapshot(Base, TenantMixin, TimestampMixin):
    """
    داشبورد وضعیت و سلامت موجودی - معادل شیت «وضعیت_موجودی».
    یک عکس‌فوری (snapshot) در لحظه‌ی اجرای MRP، نه سری زمانی روزانه (شیت اصلی هم
    فرمول‌محور و لحظه‌ای بود، نه ذخیره‌ی تاریخچه‌ی روز به روز).
    شیت «اکشن_روزانه» زیرمجموعه‌ی فیلترشده‌ی همین داده است (فقط ردیف‌هایی که نیاز به اقدام دارند)
    و به همین دلیل جدول جداگانه ندارد - از طریق فیلتر priority/status روی همین جدول در API ساخته می‌شود.
    """

    __tablename__ = "inventory_status_snapshots"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)

    current_stock = Column(Float, default=0)          # موجودی فعلی (خالص در دسترس)
    safety_stock = Column(Float, default=0)            # موجودی ایمنی (SS)
    reorder_point = Column(Float, default=0)            # نقطه سفارش مجدد (ROP) = میانگین مصرف روزانه × لیدتایم + SS
    order_up_to_level = Column(Float, default=0)        # سطح سفارش‌تا = ROP + میانگین مصرف روزانه × دوره بازبینی
    coverage_days = Column(Float, nullable=True)        # پوشش فعلی (روز) = موجودی فعلی ÷ میانگین مصرف روزانه
    inventory_value = Column(Float, default=0)          # ارزش موجودی (تومان) = موجودی × قیمت واحد

    status = Column(String(20), default="healthy")      # healthy | below_rop | below_ss | excess
    priority = Column(String(10), nullable=True)        # اولویت اقدام: 1 (بحرانی) تا 3 (کم‌اهمیت) - برای اکشن_روزانه
    recommended_action = Column(String(255), nullable=True)

    organization = relationship("Organization")
    material = relationship("Material")


class DemandSignal(Base, TenantMixin, TimestampMixin):
    """نرخ فروش/تقاضای واقعی اخیر محصول - معادل شیت «میانگین ۷ روز»، سیگنال تقاضای واقعی مستقل از MPS."""

    __tablename__ = "demand_signals"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    avg_daily_rate = Column(Float, nullable=False, default=0)  # میانگین نرخ فروش روزانه (واحد محصول)
    window_days = Column(String(10), default="7")
    captured_at = Column(Date, nullable=True)

    organization = relationship("Organization")
    product = relationship("Product")


class FinishedGoodsInventory(Base, TenantMixin, TimestampMixin):
    """موجودی کالای ساخته‌شده (محصول نهایی) در انبار فروش - معادل شیت «موجودی»."""

    __tablename__ = "finished_goods_inventory"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    on_hand_quantity = Column(Float, default=0)
    secondary_quantity = Column(Float, nullable=True)  # ستون دوم شیت اصلی (بدون برچسب واضح - نگهداری برای مرجع)
    snapshot_date = Column(Date, nullable=True)

    organization = relationship("Organization")
    product = relationship("Product")


class ActualConsumption(Base, TenantMixin, TimestampMixin):
    """
    مصرف واقعی مواد - معادل ستون «مصرف واقعی این ماه (ورود کارشناس)» در شیت
    «انحراف_مصرف_برنامه‌ای». برخلاف بقیه‌ی ورودی‌ها، این عدد در فایل اکسل اصلی هم
    دستی و توسط کارشناس وارد می‌شود (فرمول نیست) - از این رو در برنامه هم یک
    نقطه ورودی مستقل (API) لازم دارد، نه فقط Import از اکسل.
    """

    __tablename__ = "actual_consumptions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)
    period_id = Column(String(36), ForeignKey("planning_horizons.id", ondelete="CASCADE"), nullable=False, index=True)
    actual_quantity = Column(Float, nullable=False, default=0)
    entered_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    note = Column(String(255), nullable=True)

    organization = relationship("Organization")
    material = relationship("Material")
    period = relationship("PlanningHorizon")
