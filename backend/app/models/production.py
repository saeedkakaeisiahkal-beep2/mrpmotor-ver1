from sqlalchemy import Column, String, Float, ForeignKey
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.models.base import gen_uuid, TimestampMixin, TenantMixin


class ServiceLevelClassMap(Base, TenantMixin, TimestampMixin):
    """
    نقشه سطح سرویس هدف بر اساس کلاس ترکیبی ABC/XYZ - معادل جدول شیت «پارامترها»
    («نقشه سطح سرویس بر اساس کلاس»: AX=99%, AY=97%, ..., CZ=90%).
    این جدول جایگزین یک Z-Score ثابت سازمانی می‌شود: هر ماده بر اساس کلاس خودش
    سطح سرویس هدف اختصاصی (و در نتیجه موجودی ایمنی متناسب) می‌گیرد.
    """

    __tablename__ = "service_level_class_maps"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    combined_class = Column(String(2), nullable=False)  # AX, AY, AZ, BX, BY, BZ, CX, CY, CZ
    target_service_level = Column(Float, nullable=False)  # مثلا 0.99
    z_score = Column(Float, nullable=False)  # محاسبه‌شده از سطح سرویس با تابع نرمال معکوس

    organization = relationship("Organization")


class ProducibleQuantity(Base, TenantMixin, TimestampMixin):
    """
    میزان قابل‌تولید - معادل شیت «میزان_قابل‌تولید».
    سقف تولید هر محصول بر اساس موجودی کل مواد تشکیل‌دهنده (نه فقط ماده گلوگاه فرضی)،
    محاسبه‌شده با پیمایش کل خطوط BOM و یافتن محدودکننده‌ترین ماده (گلوگاه).
    این جدول حلقه اتصال مستقیم بین کنترل موجودی و برنامه‌ریزی تولید است.
    """

    __tablename__ = "producible_quantities"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)

    producible_quantity = Column(Float, default=0)  # سقف تولید (بر حسب واحد محصول)

    bottleneck_material_id = Column(String(36), ForeignKey("materials.id"), nullable=True)
    bottleneck_available = Column(Float, nullable=True)      # موجودی خالص ماده گلوگاه
    bottleneck_safety_stock = Column(Float, nullable=True)   # موجودی ایمنی ماده گلوگاه
    bottleneck_consumption_rate = Column(Float, nullable=True)  # نرخ مصرف ماده گلوگاه در این محصول

    organization = relationship("Organization")
    product = relationship("Product")
    bottleneck_material = relationship("Material")


class ProductionConstraintSummary(Base, TenantMixin, TimestampMixin):
    """
    خلاصه محدودیت تولید - معادل شیت «خلاصه_محدودیت_تولید».
    برای هر محصول مشخص می‌کند تا کدام دوره تولید امکان‌پذیر است، کدام ماده باعث توقف
    می‌شود، و از چه دوره‌ای دوباره امکان‌پذیر خواهد بود (بر اساس سفارشات باز/رهاسازی‌شده).
    نسخه فعلی در سطح دوره‌ی ماهانه است (نسخه اصلی اکسل روزانه با افق ۳۲ روز است).
    """

    __tablename__ = "production_constraint_summaries"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    run_id = Column(String(36), ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)

    status = Column(String(20), default="ok")  # ok | constrained
    constrained_from_period_id = Column(String(36), ForeignKey("planning_horizons.id"), nullable=True)
    blocking_material_id = Column(String(36), ForeignKey("materials.id"), nullable=True)
    resumes_at_period_id = Column(String(36), ForeignKey("planning_horizons.id"), nullable=True)

    organization = relationship("Organization")
    product = relationship("Product")
    blocking_material = relationship("Material")
