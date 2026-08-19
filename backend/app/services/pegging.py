"""
ماژول Pegging (ردیابی منشا تقاضا) - معادل شیت «Pegging_ردیابی_تقاضا».

برای هر خالص نیاز محاسبه‌شده روی یک ماده در یک دوره، مشخص می‌کند این نیاز از انفجار
BOM کدام محصول نهایی (و در چه سطحی از BOM) ناشی شده است. این قابلیت به برنامه‌ریز
اجازه می‌دهد بفهمد «چرا» باید این مقدار خاص خریداری شود.
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import BomLine
from app.models.planning import MpsEntry, PlanningHorizon
from app.models.mrp import MrpRun
from app.models.advanced import PeggingRecord


def build_pegging(db: Session, org_id: str, run: MrpRun) -> list[PeggingRecord]:
    periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .all()
    )
    mps_entries = (
        db.query(MpsEntry)
        .filter(MpsEntry.organization_id == org_id, MpsEntry.period_id.in_([p.id for p in periods]))
        .all()
    )

    bom_by_parent: dict[str, list[BomLine]] = defaultdict(list)
    for line in db.query(BomLine).filter(BomLine.organization_id == org_id).all():
        bom_by_parent[line.parent_product_id].append(line)

    records: list[PeggingRecord] = []

    def explode(product_id, source_product_id, source_mps_id, quantity, period_id, level, visited):
        if product_id in visited:
            return
        visited = visited | {product_id}
        for line in bom_by_parent.get(product_id, []):
            effective_qty = quantity * line.quantity_per * (1 + (line.scrap_rate or 0))
            record = PeggingRecord(
                organization_id=org_id,
                run_id=run.id,
                material_id=line.material_id,
                child_product_id=line.child_product_id,
                source_product_id=source_product_id,
                source_mps_id=source_mps_id,
                bom_level=level,
                period_id=period_id,
                quantity_required=round(effective_qty, 2),
            )
            db.add(record)
            records.append(record)
            if line.child_product_id:
                explode(line.child_product_id, source_product_id, source_mps_id, effective_qty, period_id, level + 1, visited)

    for entry in mps_entries:
        explode(entry.product_id, entry.product_id, entry.id, entry.planned_quantity, entry.period_id, 1, set())

    db.commit()
    return records
