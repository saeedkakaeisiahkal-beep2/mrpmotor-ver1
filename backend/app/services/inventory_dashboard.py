"""
داشبورد وضعیت موجودی + اکشن روزانه - معادل شیت‌های «وضعیت_موجودی» و «اکشن_روزانه».

هر دو شیت اصلی در فایل اکسل کاملاً فرمول‌محور بودند (بدون مقدار cache‌شده)، پس این
مقادیر اینجا واقعاً محاسبه می‌شوند، نه Import. فرمول‌ها:

  ROP (نقطه سفارش مجدد) = میانگین مصرف روزانه × لیدتایم (روز) + موجودی ایمنی
  سطح سفارش‌تا = ROP + میانگین مصرف روزانه × سیاست پوشش انبار (روز، از پارامترها)
  پوشش فعلی (روز) = موجودی فعلی ÷ میانگین مصرف روزانه
  ارزش موجودی = موجودی فعلی × قیمت واحد
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Material, BomLine
from app.models.planning import PlanningHorizon, MpsEntry, InventoryIntake, Parameter
from app.models.mrp import MrpRun
from app.models.dashboard import InventoryStatusSnapshot


def _get_review_period_days(db: Session, org_id: str) -> float:
    param = (
        db.query(Parameter)
        .filter(Parameter.organization_id == org_id, Parameter.key.like("%سیاست پوشش انبار%"))
        .first()
    )
    if param and param.value:
        try:
            return float(param.value)
        except ValueError:
            pass
    return 15.0  # پیش‌فرض فایل اصلی: ۱۵ روز


def average_daily_consumption(db: Session, org_id: str) -> dict[str, float]:
    """میانگین مصرف روزانه هر ماده از روی MPS ماهانه exploded شده در BOM (نیاز ماهانه ÷ ۳۰)."""
    bom_lines = db.query(BomLine).filter(BomLine.organization_id == org_id).all()
    mps_entries = db.query(MpsEntry).filter(MpsEntry.organization_id == org_id).all()
    mps_by_product: dict[str, float] = defaultdict(float)
    for e in mps_entries:
        mps_by_product[e.product_id] += e.planned_quantity

    period_count = db.query(PlanningHorizon).filter(PlanningHorizon.organization_id == org_id).count() or 1

    monthly_usage: dict[str, float] = defaultdict(float)
    for line in bom_lines:
        if not line.material_id:
            continue
        monthly_usage[line.material_id] += mps_by_product.get(line.parent_product_id, 0) * line.quantity_per

    return {mid: (total / period_count) / 30.0 for mid, total in monthly_usage.items()}


def generate_inventory_status_snapshot(db: Session, org_id: str, run: MrpRun) -> list[InventoryStatusSnapshot]:
    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    review_period_days = _get_review_period_days(db, org_id)
    avg_daily = average_daily_consumption(db, org_id)

    current_stock: dict[str, float] = defaultdict(float)
    for intake in db.query(InventoryIntake).filter(InventoryIntake.organization_id == org_id):
        if intake.material_id:
            current_stock[intake.material_id] += intake.on_hand_quantity

    records = []
    for m in materials:
        stock = current_stock.get(m.id, 0.0)
        ss = m.safety_stock or 0.0
        daily_rate = avg_daily.get(m.id, 0.0)

        rop = daily_rate * (m.lead_time_days or 0) + ss
        order_up_to = rop + daily_rate * review_period_days
        coverage_days = (stock / daily_rate) if daily_rate > 0 else None
        value = stock * (m.unit_cost or 0)

        if stock < ss:
            status, priority, action = "below_ss", "1", "سفارش فوری - زیر موجودی ایمنی"
        elif stock < rop:
            status, priority, action = "below_rop", "2", "سفارش‌گذاری - زیر نقطه سفارش مجدد"
        elif ss > 0 and stock > order_up_to * 2:
            status, priority, action = "excess", "3", "بررسی مازاد موجودی"
        else:
            status, priority, action = "healthy", None, None

        records.append(
            InventoryStatusSnapshot(
                organization_id=org_id,
                run_id=run.id,
                material_id=m.id,
                current_stock=round(stock, 2),
                safety_stock=round(ss, 2),
                reorder_point=round(rop, 2),
                order_up_to_level=round(order_up_to, 2),
                coverage_days=round(coverage_days, 1) if coverage_days is not None else None,
                inventory_value=round(value, 2),
                status=status,
                priority=priority,
                recommended_action=action,
            )
        )

    db.bulk_save_objects(records)
    db.commit()
    return records
