"""
شمارش دوره‌ای (Cycle Count) - بخش ۳.۵ پرامت.
بر اساس کلاس ABC هر ماده، تناوب شمارش تعیین می‌شود: A ماهانه، B فصلی، C سالانه.
"""

from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.models.materials import Material
from app.models.planning import InventoryIntake
from app.models.cycle_count import CycleCount, CYCLE_COUNT_FREQUENCY_DAYS


def generate_due_cycle_counts(db: Session, org_id: str) -> list[CycleCount]:
    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    today = date.today()

    current_stock: dict[str, float] = {}
    for intake in db.query(InventoryIntake).filter(InventoryIntake.organization_id == org_id):
        if intake.material_id:
            current_stock[intake.material_id] = current_stock.get(intake.material_id, 0) + intake.on_hand_quantity

    created = []
    for m in materials:
        freq_days = CYCLE_COUNT_FREQUENCY_DAYS.get(m.abc_class or "C", 365)

        last_count = (
            db.query(CycleCount)
            .filter(CycleCount.organization_id == org_id, CycleCount.material_id == m.id)
            .order_by(CycleCount.count_date.desc())
            .first()
        )
        if last_count and (today - last_count.count_date).days < freq_days:
            continue  # هنوز موعدش نرسیده

        cc = CycleCount(
            organization_id=org_id,
            material_id=m.id,
            count_date=today,
            system_qty=current_stock.get(m.id, 0.0),
        )
        db.add(cc)
        created.append(cc)

    db.commit()
    return created


def submit_cycle_count_result(db: Session, org_id: str, cycle_count_id: str, counted_qty: float) -> CycleCount:
    cc = db.query(CycleCount).filter(CycleCount.id == cycle_count_id, CycleCount.organization_id == org_id).first()
    if not cc:
        raise ValueError("یافت نشد")
    cc.counted_qty = counted_qty
    cc.variance_percent = round(((counted_qty - cc.system_qty) / cc.system_qty * 100), 2) if cc.system_qty else None
    db.commit()
    return cc
