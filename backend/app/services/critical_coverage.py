"""
پوشش روزانه کالاهای بحرانی - معادل شیت «پوشش_روزانه_بحرانی».

برای مواد بحرانی (کلاس A یا در وضعیت below_rop/below_ss طبق آخرین Snapshot)، موجودی را
روز به روز (نه ماه به ماه) پیش‌بینی می‌کند تا دقیقاً روز افت زیر موجودی ایمنی و روز
اتمام موجودی (Stockout) مشخص شود - سطح جزئیاتی که Netting ماهانه نمی‌تواند بدهد.
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Material
from app.models.planning import InventoryIntake
from app.models.mrp import MrpRun
from app.models.dashboard import InventoryStatusSnapshot
from app.models.daily import DailyPeriod
from app.services.daily_production import ensure_daily_periods
from app.services.inventory_dashboard import average_daily_consumption


def get_critical_material_ids(db: Session, org_id: str, run: MrpRun) -> set[str]:
    """مواد بحرانی = کلاس A (ABC) یا در وضعیت below_rop/below_ss در آخرین Snapshot موجودی."""
    critical_by_class = {
        m.id for m in db.query(Material).filter(Material.organization_id == org_id, Material.abc_class == "A")
    }
    critical_by_status = {
        s.material_id
        for s in db.query(InventoryStatusSnapshot).filter(
            InventoryStatusSnapshot.organization_id == org_id,
            InventoryStatusSnapshot.run_id == run.id,
            InventoryStatusSnapshot.status.in_(["below_rop", "below_ss"]),
        )
    }
    return critical_by_class | critical_by_status


def generate_critical_daily_coverage(db: Session, org_id: str, run: MrpRun):
    from app.models.daily import DailyCriticalCoverage

    daily_periods = ensure_daily_periods(db, org_id)
    critical_ids = get_critical_material_ids(db, org_id, run)
    if not critical_ids:
        return []

    avg_daily = average_daily_consumption(db, org_id)

    current_stock: dict[str, float] = defaultdict(float)
    for intake in db.query(InventoryIntake).filter(InventoryIntake.organization_id == org_id):
        if intake.material_id:
            current_stock[intake.material_id] += intake.on_hand_quantity

    materials_by_id = {
        m.id: m for m in db.query(Material).filter(Material.organization_id == org_id, Material.id.in_(critical_ids))
    }

    output = []
    for material_id in critical_ids:
        material = materials_by_id.get(material_id)
        if not material:
            continue
        daily_rate = avg_daily.get(material_id, 0.0)
        ss = material.safety_stock or 0.0
        stock = current_stock.get(material_id, 0.0)

        below_ss_flagged = False
        stockout_flagged = False

        for period in daily_periods:
            stock -= daily_rate
            is_below_ss = 1 if (not below_ss_flagged and stock < ss) else 0
            is_stockout = 1 if (not stockout_flagged and stock <= 0) else 0
            if is_below_ss:
                below_ss_flagged = True
            if is_stockout:
                stockout_flagged = True

            record = DailyCriticalCoverage(
                organization_id=org_id,
                run_id=run.id,
                material_id=material_id,
                daily_period_id=period.id,
                projected_end_of_day_stock=round(stock, 2),
                daily_consumption=round(daily_rate, 2),
                is_below_safety_stock=is_below_ss,
                is_stockout=is_stockout,
            )
            db.add(record)
            output.append(record)

    db.commit()
    return output
