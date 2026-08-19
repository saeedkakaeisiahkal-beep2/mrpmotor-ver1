"""
موتور تولید اعلان‌های خودکار - بخش ۴ پرامت. پس از هر اجرای MRP فراخوانی می‌شود و
تمام شرایط هشدار ذکرشده در پرامت را بررسی می‌کند.
"""

from datetime import date
from sqlalchemy.orm import Session

from app.models.mrp import MrpRun, MrpResult
from app.models.dashboard import InventoryStatusSnapshot
from app.models.procurement import PurchaseOrder
from app.models.production_execution import WorkCenter
from app.models.notification import create_notification
from app.services.crp import calculate_crp


def generate_notifications_for_run(db: Session, org_id: str, run: MrpRun) -> int:
    count = 0

    # ۱. Action Message های Expedite/Cancel
    critical_actions = (
        db.query(MrpResult)
        .filter(MrpResult.run_id == run.id, MrpResult.organization_id == org_id,
                MrpResult.action_code.in_(["expedite", "cancel"]))
        .all()
    )
    for r in critical_actions:
        create_notification(
            db, org_id, category=r.action_code, severity="critical" if r.action_code == "expedite" else "warning",
            message=f"Action Message: {r.action_code} برای ماده در دوره {r.period_id}",
            entity_type="MrpResult", entity_id=r.id,
        )
        count += 1

    # ۲. موجودی زیر Safety Stock
    below_ss = (
        db.query(InventoryStatusSnapshot)
        .filter(InventoryStatusSnapshot.organization_id == org_id, InventoryStatusSnapshot.run_id == run.id,
                InventoryStatusSnapshot.status == "below_ss")
        .all()
    )
    for s in below_ss:
        create_notification(
            db, org_id, category="below_safety_stock", severity="critical",
            message=f"موجودی ماده زیر سطح ایمنی است (موجودی: {s.current_stock}, SS: {s.safety_stock})",
            entity_type="Material", entity_id=s.material_id,
        )
        count += 1

    # ۳. OTIF Breach - سفارشات خریدی که از موعد گذشته و هنوز دریافت نشده
    overdue_pos = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.organization_id == org_id, PurchaseOrder.status == "open",
                PurchaseOrder.expected_receipt_date < date.today())
        .all()
    )
    for po in overdue_pos:
        create_notification(
            db, org_id, category="otif_breach", severity="warning",
            message=f"سفارش خرید از موعد دریافت ({po.expected_receipt_date}) عقب افتاده",
            entity_type="PurchaseOrder", entity_id=po.id,
        )
        count += 1

    # ۴. Work Center اورلود (Capacity > 100%)
    for wc_load in calculate_crp(db, org_id):
        if wc_load["overload_flag"]:
            create_notification(
                db, org_id, category="overload", severity="warning",
                message=f"خط تولید {wc_load['work_center_code']} اورلود است (بار: {wc_load['load_percent']}٪)",
                entity_type="WorkCenter", entity_id=wc_load["work_center_id"],
            )
            count += 1

    db.commit()
    return count
