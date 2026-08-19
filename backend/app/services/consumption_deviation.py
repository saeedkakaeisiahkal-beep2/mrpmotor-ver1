"""
انحراف مصرف برنامه‌ای - معادل شیت «انحراف_مصرف_برنامه‌ای».
برخلاف بقیه ماژول‌ها، ورودی «مصرف واقعی» در فایل اکسل اصلی هم دستی بود (فرمول نبود)
و کارشناس هر ماه آن را وارد می‌کرد. در این برنامه از طریق API مربوط به ActualConsumption
ثبت می‌شود؛ این سرویس فقط مصرف برنامه‌ای (از BOM Explosion) را با آن مقایسه می‌کند.
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Material, BomLine
from app.models.planning import MpsEntry
from app.models.dashboard import ActualConsumption


def get_planned_consumption(db: Session, org_id: str, period_id: str) -> dict[str, float]:
    """مصرف برنامه‌ای هر ماده در یک دوره مشخص، از انفجار BOM روی MPS همان دوره."""
    bom_lines = db.query(BomLine).filter(BomLine.organization_id == org_id).all()
    mps_entries = (
        db.query(MpsEntry)
        .filter(MpsEntry.organization_id == org_id, MpsEntry.period_id == period_id)
        .all()
    )
    mps_by_product = {e.product_id: e.planned_quantity for e in mps_entries}

    planned: dict[str, float] = defaultdict(float)
    for line in bom_lines:
        if not line.material_id:
            continue
        qty = mps_by_product.get(line.parent_product_id, 0)
        if qty:
            planned[line.material_id] += qty * line.quantity_per * (1 + (line.scrap_rate or 0))
    return planned


def get_consumption_deviation_report(db: Session, org_id: str, period_id: str) -> list[dict]:
    planned = get_planned_consumption(db, org_id, period_id)
    actuals = (
        db.query(ActualConsumption)
        .filter(ActualConsumption.organization_id == org_id, ActualConsumption.period_id == period_id)
        .all()
    )
    actual_by_material = {a.material_id: a.actual_quantity for a in actuals}
    materials_by_id = {m.id: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}

    all_material_ids = set(planned.keys()) | set(actual_by_material.keys())
    report = []
    for mid in all_material_ids:
        material = materials_by_id.get(mid)
        if not material:
            continue
        plan_qty = planned.get(mid, 0.0)
        actual_qty = actual_by_material.get(mid)
        if actual_qty is None:
            continue  # فقط موادی که مصرف واقعی برایشان ثبت شده در گزارش می‌آیند
        deviation_qty = actual_qty - plan_qty
        deviation_pct = (deviation_qty / plan_qty * 100) if plan_qty else None
        financial_impact = deviation_qty * (material.unit_cost or 0)

        if deviation_pct is None:
            status = "بدون مبنای مقایسه"
        elif abs(deviation_pct) <= 5:
            status = "طبیعی"
        elif deviation_pct > 5:
            status = "مصرف بیش از برنامه"
        else:
            status = "مصرف کمتر از برنامه"

        report.append(
            {
                "material_id": mid,
                "material_code": material.code,
                "material_name": material.name,
                "planned_quantity": round(plan_qty, 2),
                "actual_quantity": round(actual_qty, 2),
                "deviation_quantity": round(deviation_qty, 2),
                "deviation_percentage": round(deviation_pct, 1) if deviation_pct is not None else None,
                "financial_impact": round(financial_impact, 2),
                "status": status,
            }
        )

    return sorted(report, key=lambda x: abs(x["financial_impact"]), reverse=True)
