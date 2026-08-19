"""
برنامه‌ریزی تولید روزانه - معادل شیت‌های «نقشه_برنامه_روزانه» و «تحلیل_تولید_روزانه».

افق این ماژول کوتاه‌مدت است (پیش‌فرض ۳۲ روز از امروز، مطابق شیت اصلی)، برخلاف افق
۳۶ ماهه‌ی MRP اصلی. تقاضای روزانه از تقسیم تقاضای ماه جاری (اولین دوره‌ی PlanningHorizon)
بر تعداد روزهای همان ماه به دست می‌آید. تولید روزانه به‌صورت پیش‌فرض برابر تقاضا فرض
می‌شود (یعنی برنامه تولید، تقاضا را پوشش می‌دهد) مگر این‌که کاربر مقدار دستی وارد کند -
دقیقاً مطابق راهنمای شیت اصلی: «ورودی دستی (خالی = هنوز واردنشده)».
"""

from datetime import date, timedelta
from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Product
from app.models.planning import PlanningHorizon, MpsEntry, Parameter
from app.models.daily import DailyPeriod, DailyProductionPlan

DEFAULT_DAILY_HORIZON = 32  # مطابق افق ۳۲ روزه‌ی شیت اصلی


def ensure_daily_periods(db: Session, org_id: str, horizon_days: int = DEFAULT_DAILY_HORIZON) -> list[DailyPeriod]:
    existing = (
        db.query(DailyPeriod)
        .filter(DailyPeriod.organization_id == org_id)
        .order_by(DailyPeriod.sequence)
        .all()
    )
    if existing and len(existing) >= horizon_days:
        return existing[:horizon_days]

    # اگر افق قبلی کوتاه‌تر از هدف بود، کامل می‌کنیم؛ در غیر این صورت از نو می‌سازیم
    db.query(DailyPeriod).filter(DailyPeriod.organization_id == org_id).delete()
    db.commit()

    today = date.today()
    periods = []
    for i in range(horizon_days):
        d = DailyPeriod(organization_id=org_id, date=today + timedelta(days=i), sequence=i + 1)
        db.add(d)
        periods.append(d)
    db.commit()
    return periods


def _days_in_current_month(db: Session, org_id: str) -> float:
    param = db.query(Parameter).filter(Parameter.organization_id == org_id, Parameter.key.like("%تعداد روز هر ماه%")).first()
    if param and param.value:
        try:
            return float(param.value)
        except ValueError:
            pass
    return 30.0


def generate_daily_production_plan(db: Session, org_id: str) -> list[DailyProductionPlan]:
    """
    تقاضای روزانه هر محصول را از تقاضای MPS ماه جاری (اولین دوره‌ی افق ماهانه) می‌سازد
    و رکورد روزانه برای هر (محصول × روز) در افق ۳۲ روزه ایجاد/به‌روزرسانی می‌کند.
    مقادیر دستی (planned_production که کاربر قبلاً ثبت کرده) حفظ می‌شوند.
    """
    daily_periods = ensure_daily_periods(db, org_id)
    days_per_month = _days_in_current_month(db, org_id)

    first_period = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .first()
    )
    if not first_period:
        return []

    mps_current_month = (
        db.query(MpsEntry)
        .filter(MpsEntry.organization_id == org_id, MpsEntry.period_id == first_period.id)
        .all()
    )
    monthly_demand_by_product: dict[str, float] = defaultdict(float)
    for e in mps_current_month:
        monthly_demand_by_product[e.product_id] += e.planned_quantity

    existing_manual = {
        (p.product_id, p.daily_period_id): p
        for p in db.query(DailyProductionPlan)
        .filter(DailyProductionPlan.organization_id == org_id, DailyProductionPlan.is_manual_override == 1)
        .all()
    }

    db.query(DailyProductionPlan).filter(
        DailyProductionPlan.organization_id == org_id, DailyProductionPlan.is_manual_override == 0
    ).delete()
    db.commit()

    output = []
    for product_id, monthly_qty in monthly_demand_by_product.items():
        if not monthly_qty:
            continue
        daily_demand = monthly_qty / days_per_month
        running_inventory = 0.0

        for period in daily_periods:
            manual = existing_manual.get((product_id, period.id))
            if manual:
                production = manual.planned_production if manual.planned_production is not None else daily_demand
                export = manual.export_production or 0
                running_inventory += production - daily_demand - export
                manual.planned_demand = round(daily_demand, 2)
                manual.end_of_day_inventory = round(running_inventory, 2)
                output.append(manual)
                continue

            production = daily_demand  # پیش‌فرض: تولید = تقاضا (فرض پوشش کامل)
            running_inventory += production - daily_demand
            record = DailyProductionPlan(
                organization_id=org_id,
                product_id=product_id,
                daily_period_id=period.id,
                planned_demand=round(daily_demand, 2),
                planned_production=None,
                export_production=0,
                end_of_day_inventory=round(running_inventory, 2),
                is_manual_override=0,
            )
            db.add(record)
            output.append(record)

    db.commit()
    return output


def set_manual_daily_production(
    db: Session, org_id: str, product_id: str, daily_period_id: str, production_qty: float, export_qty: float = 0
) -> DailyProductionPlan:
    """ثبت مقدار تولید روزانه‌ی دستی برای یک محصول در یک روز مشخص (سلول‌های آبی شیت اصلی)."""
    record = (
        db.query(DailyProductionPlan)
        .filter(
            DailyProductionPlan.organization_id == org_id,
            DailyProductionPlan.product_id == product_id,
            DailyProductionPlan.daily_period_id == daily_period_id,
        )
        .first()
    )
    if not record:
        record = DailyProductionPlan(
            organization_id=org_id,
            product_id=product_id,
            daily_period_id=daily_period_id,
            planned_demand=0,
        )
        db.add(record)

    record.planned_production = production_qty
    record.export_production = export_qty
    record.is_manual_override = 1
    db.commit()

    # بازمحاسبه‌ی موجودی پایان روز تجمعی برای این محصول از این روز به بعد
    _recompute_end_of_day_inventory(db, org_id, product_id)
    db.refresh(record)
    return record


def _recompute_end_of_day_inventory(db: Session, org_id: str, product_id: str) -> None:
    plans = (
        db.query(DailyProductionPlan)
        .join(DailyPeriod, DailyProductionPlan.daily_period_id == DailyPeriod.id)
        .filter(DailyProductionPlan.organization_id == org_id, DailyProductionPlan.product_id == product_id)
        .order_by(DailyPeriod.sequence)
        .all()
    )
    running = 0.0
    for p in plans:
        production = p.planned_production if p.planned_production is not None else p.planned_demand
        running += production - p.planned_demand - (p.export_production or 0)
        p.end_of_day_inventory = round(running, 2)
    db.commit()
