from sqlalchemy import Column, String, Float, Integer, Date, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class DailyPeriod(Base, TenantMixin, TimestampMixin):
    """
    دوره‌ی روزانه - افق کوتاه‌مدت (پیش‌فرض ۳۲ روز از امروز)، معادل مبنای زمانی شیت‌های
    «تحلیل_تولید_روزانه»، «پوشش_روزانه_بحرانی» و «نقشه_برنامه_روزانه». این یک افق مجزا
    و با گرانولاریت متفاوت از PlanningHorizon ماهانه است (که برای Netting ماهانه غلتان است).
    """

    __tablename__ = "daily_periods"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    date = Column(Date, nullable=False, index=True)
    sequence = Column(Integer, nullable=False)  # روز ۱ تا ۳۲

    organization = relationship("Organization")


class DailyProductionPlan(Base, TenantMixin, TimestampMixin):
    """
    برنامه تولید روزانه هر محصول - معادل شیت «تحلیل_تولید_روزانه» (۴ ردیف per محصول:
    تقاضای روزانه، تولید روزانه، تولید صادراتی، موجودی پایان روز) که اینجا در یک ردیف
    per (محصول × روز) نگه داشته می‌شود. «نقشه_برنامه_روزانه» صرفاً نگاشت این ردیف‌ها به
    شماره‌سطر شیت اصلی بود و در این معماری دیگر لازم نیست (چون داده رابطه‌ای است، نه شیت مسطح).
    """

    __tablename__ = "daily_production_plans"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    daily_period_id = Column(String(36), ForeignKey("daily_periods.id", ondelete="CASCADE"), nullable=False, index=True)

    planned_demand = Column(Float, default=0)          # تقاضای روزانه (از تقسیم MPS ماهانه بر روزهای کاری)
    planned_production = Column(Float, nullable=True)   # تولید روزانه - ورودی دستی؛ خالی = فرض تولید برابر تقاضا
    export_production = Column(Float, default=0)        # تولید صادراتی از همین خط
    end_of_day_inventory = Column(Float, default=0)     # موجودی پایان روز - محاسبه‌شده (تجمعی)

    is_manual_override = Column(Integer, default=0)     # آیا planned_production دستی وارد شده یا پیش‌فرض است

    organization = relationship("Organization")
    product = relationship("Product")
    daily_period = relationship("DailyPeriod")


class DailyCriticalCoverage(Base, TenantMixin, TimestampMixin):
    """
    پوشش روزانه کالاهای بحرانی - معادل شیت «پوشش_روزانه_بحرانی».
    برای مواد بحرانی (کلاس A یا در وضعیت below_rop/below_ss)، موجودی روز به روز را
    پیش‌بینی می‌کند تا دقیقاً مشخص شود چه روزی موجودی زیر SS می‌افتد و چه روزی به صفر می‌رسد.
    """

    __tablename__ = "daily_critical_coverages"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(String(36), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)
    daily_period_id = Column(String(36), ForeignKey("daily_periods.id", ondelete="CASCADE"), nullable=False, index=True)

    projected_end_of_day_stock = Column(Float, default=0)
    daily_consumption = Column(Float, default=0)
    is_below_safety_stock = Column(Integer, default=0)
    is_stockout = Column(Integer, default=0)

    organization = relationship("Organization")
    material = relationship("Material")
    daily_period = relationship("DailyPeriod")
