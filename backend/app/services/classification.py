"""
ماژول طبقه‌بندی ABC/XYZ - معادل شیت «طبقه‌بندی_ABC_XYZ».

ABC: بر اساس ارزش مصرف سالانه (Pareto) - مرتب‌سازی نزولی و تجمیع درصد:
  A تا ۸۰٪ اول، B تا ۹۵٪، C باقی‌مانده.
XYZ: بر اساس ضریب تغییرات تقاضا (Coefficient of Variation = std_dev / mean):
  X: CV <= 0.5 (تقاضای پایدار)، Y: 0.5 < CV <= 1.0 (نوسان متوسط)، Z: CV > 1.0 (نامنظم)
"""

import statistics
from sqlalchemy.orm import Session

from app.models.materials import Material, BomLine
from app.models.planning import MpsEntry, PlanningHorizon, Parameter
from app.models.advanced import AbcXyzClassification
from app.models.production import ServiceLevelClassMap


def _get_threshold(db: Session, org_id: str, key: str, default: float) -> float:
    param = db.query(Parameter).filter(Parameter.organization_id == org_id, Parameter.key == key).first()
    if param and param.value:
        try:
            return float(param.value)
        except ValueError:
            pass
    return default


def classify_abc_xyz(db: Session, org_id: str) -> list[AbcXyzClassification]:
    abc_threshold_a = _get_threshold(db, org_id, "abc_threshold_a", 0.8) * 100
    abc_threshold_b = _get_threshold(db, org_id, "abc_threshold_b", 0.95) * 100
    xyz_threshold_x = _get_threshold(db, org_id, "xyz_threshold_x", 0.5)
    xyz_threshold_y = _get_threshold(db, org_id, "xyz_threshold_y", 1.0)

    service_level_map = {
        s.combined_class: s.z_score
        for s in db.query(ServiceLevelClassMap).filter(ServiceLevelClassMap.organization_id == org_id).all()
    }

    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .all()
    )
    period_ids = [p.id for p in periods]

    # مصرف ماهانه هر ماده از طریق ضرب quantity_per در MPS (تقریب ساده مبتنی بر BOM سطح اول + غیرمستقیم)
    bom_lines = db.query(BomLine).filter(BomLine.organization_id == org_id).all()
    mps_entries = (
        db.query(MpsEntry)
        .filter(MpsEntry.organization_id == org_id, MpsEntry.period_id.in_(period_ids))
        .all()
    )
    mps_by_product_period: dict[tuple, float] = {}
    for e in mps_entries:
        mps_by_product_period[(e.product_id, e.period_id)] = (
            mps_by_product_period.get((e.product_id, e.period_id), 0) + e.planned_quantity
        )

    monthly_usage: dict[str, dict[str, float]] = {m.id: {pid: 0.0 for pid in period_ids} for m in materials}
    for line in bom_lines:
        if not line.material_id:
            continue
        for pid in period_ids:
            mps_qty = mps_by_product_period.get((line.parent_product_id, pid), 0.0)
            monthly_usage[line.material_id][pid] = monthly_usage[line.material_id].get(pid, 0) + mps_qty * line.quantity_per

    results = []
    usage_values = {}
    for m in materials:
        series = list(monthly_usage.get(m.id, {}).values())
        annual_qty = sum(series)
        usage_values[m.id] = annual_qty * (m.unit_cost or 1.0)

    ranked = sorted(materials, key=lambda m: usage_values.get(m.id, 0), reverse=True)
    total_value = sum(usage_values.values()) or 1.0
    cumulative = 0.0

    for m in ranked:
        value = usage_values.get(m.id, 0)
        cumulative += value
        cum_pct = cumulative / total_value * 100

        if cum_pct <= abc_threshold_a:
            abc = "A"
        elif cum_pct <= abc_threshold_b:
            abc = "B"
        else:
            abc = "C"

        series = list(monthly_usage.get(m.id, {}).values())
        mean = statistics.mean(series) if series else 0
        std_dev = statistics.pstdev(series) if len(series) > 1 else 0
        cv = (std_dev / mean) if mean > 0 else 0

        if cv <= xyz_threshold_x:
            xyz = "X"
        elif cv <= xyz_threshold_y:
            xyz = "Y"
        else:
            xyz = "Z"

        record = AbcXyzClassification(
            organization_id=org_id,
            material_id=m.id,
            annual_usage_value=round(value, 2),
            cumulative_percentage=round(cum_pct, 2),
            coefficient_of_variation=round(cv, 3),
            abc_class=abc,
            xyz_class=xyz,
            combined_class=f"{abc}{xyz}",
        )
        db.add(record)
        results.append(record)

        # به‌روزرسانی مستقیم روی مستر دیتای ماده هم برای دسترسی سریع در لیست‌ها
        m.abc_class = abc
        m.xyz_class = xyz
        combined = f"{abc}{xyz}"
        if combined in service_level_map:
            m.service_level_z = service_level_map[combined]

    db.commit()
    return results
