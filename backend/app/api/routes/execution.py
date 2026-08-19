"""
گردش کار اجرایی - بخش ۴ پرامت Enterprise: تبدیل Planned Order به Work Order
(Production Planner) و Purchase Requisition -> PO (Inventory Controller)، به همراه
Audit Trail کامل روی هر تغییر وضعیت.
"""

import json
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id, get_current_user, require_role
from app.models.organization import User, UserRole
from app.models.mrp import MrpResult
from app.models.production_execution import WorkOrder, WorkOrderStatus, WorkCenter
from app.models.procurement import PurchaseRequisition, PurchaseOrder, PRStatus, POStatus
from app.models.audit import record_audit

router = APIRouter(prefix="/api", tags=["execution-workflow"])


# ==================== Work Orders (Production Planner) ====================

@router.post("/work-orders/from-mps/{mps_entry_id}")
def create_work_order_from_mps(
    mps_entry_id: str,
    work_center_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.production_planner)),
):
    """
    تبدیل یک ردیف MPS (برنامه تولید محصول) به Work Order قابل‌اجرا - بخش ۴ گردش کار.
    توجه معماری: MrpResult فقط سطح مواد (Dependent Demand) را نت می‌کند؛ تولید خودِ
    محصولات (Independent Demand) از MPS می‌آید، پس منشا صحیح Work Order، MPS است.
    """
    from app.models.planning import MpsEntry

    mps = db.query(MpsEntry).filter(MpsEntry.id == mps_entry_id, MpsEntry.organization_id == org_id).first()
    if not mps:
        raise HTTPException(status_code=404, detail="ردیف MPS یافت نشد")

    wo = WorkOrder(
        organization_id=org_id,
        product_id=mps.product_id,
        source_mrp_result_id=None,
        quantity=mps.planned_quantity,
        work_center_id=work_center_id,
        status=WorkOrderStatus.released,
        created_by_user_id=current_user.id,
    )
    db.add(wo)
    db.commit()
    db.refresh(wo)

    record_audit(db, org_id, current_user.id, "create_work_order", "WorkOrder", wo.id,
                 after_value=json.dumps({"quantity": wo.quantity, "status": wo.status.value}))
    db.commit()

    return {"id": wo.id, "status": wo.status, "quantity": wo.quantity}


@router.get("/work-orders")
def list_work_orders(
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(WorkOrder).filter(WorkOrder.organization_id == org_id)
    if status_filter:
        query = query.filter(WorkOrder.status == status_filter)
    items = query.order_by(WorkOrder.created_at.desc()).all()
    return [
        {
            "id": w.id,
            "product_id": w.product_id,
            "quantity": w.quantity,
            "work_center_id": w.work_center_id,
            "status": w.status,
            "scheduled_start": w.scheduled_start,
            "scheduled_end": w.scheduled_end,
        }
        for w in items
    ]


@router.post("/work-orders/{wo_id}/status")
def update_work_order_status(
    wo_id: str,
    new_status: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.production_planner)),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id, WorkOrder.organization_id == org_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="یافت نشد")
    if new_status not in [s.value for s in WorkOrderStatus]:
        raise HTTPException(status_code=400, detail="وضعیت نامعتبر")

    before = wo.status.value
    wo.status = WorkOrderStatus(new_status)
    db.commit()

    record_audit(db, org_id, current_user.id, "update_work_order_status", "WorkOrder", wo.id,
                 before_value=before, after_value=new_status)
    db.commit()
    return {"status": wo.status}


@router.post("/work-centers")
def create_work_center(
    code: str,
    name: str,
    capacity_per_shift_hours: float = 8.0,
    shifts_per_day: int = 1,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    _user: User = Depends(require_role(UserRole.mrp_controller, UserRole.production_planner)),
):
    wc = WorkCenter(
        organization_id=org_id, code=code, name=name,
        capacity_per_shift_hours=capacity_per_shift_hours, shifts_per_day=shifts_per_day,
    )
    db.add(wc)
    db.commit()
    db.refresh(wc)
    return {"id": wc.id}


@router.get("/work-centers")
def list_work_centers(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    items = db.query(WorkCenter).filter(WorkCenter.organization_id == org_id).all()
    return [{"id": w.id, "code": w.code, "name": w.name, "is_bottleneck": w.is_bottleneck} for w in items]


# ==================== Purchase Requisition -> PO (Inventory Controller) ====================

@router.post("/purchase-requisitions/from-release/{release_id}")
def create_pr_from_release(
    release_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    """ساخت PR از روی یک رهاسازی سفارش خرید تأییدشده - بخش ۴ گردش کار."""
    from app.models.advanced import PurchaseOrderRelease

    release = (
        db.query(PurchaseOrderRelease)
        .filter(PurchaseOrderRelease.id == release_id, PurchaseOrderRelease.organization_id == org_id)
        .first()
    )
    if not release:
        raise HTTPException(status_code=404, detail="یافت نشد")

    pr = PurchaseRequisition(
        organization_id=org_id,
        source_release_id=release.id,
        material_id=release.material_id,
        quantity=release.recommended_quantity,
        needed_by_date=release.due_date,
        status=PRStatus.submitted,
        submitted_by_user_id=current_user.id,
    )
    db.add(pr)
    db.commit()
    db.refresh(pr)

    record_audit(db, org_id, current_user.id, "create_pr", "PurchaseRequisition", pr.id)
    db.commit()
    return {"id": pr.id, "status": pr.status}


@router.post("/purchase-requisitions/{pr_id}/approve")
def approve_pr(
    pr_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    from datetime import datetime, timezone

    pr = db.query(PurchaseRequisition).filter(PurchaseRequisition.id == pr_id, PurchaseRequisition.organization_id == org_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="یافت نشد")

    pr.status = PRStatus.approved
    pr.approved_by_user_id = current_user.id
    pr.approved_at = datetime.now(timezone.utc)
    db.commit()

    record_audit(db, org_id, current_user.id, "approve_pr", "PurchaseRequisition", pr.id, after_value="approved")
    db.commit()
    return {"status": pr.status}


@router.post("/purchase-requisitions/{pr_id}/convert-to-po")
def convert_pr_to_po(
    pr_id: str,
    supplier_name: str,
    expected_receipt_date: date,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    pr = db.query(PurchaseRequisition).filter(PurchaseRequisition.id == pr_id, PurchaseRequisition.organization_id == org_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="یافت نشد")
    if pr.status != PRStatus.approved:
        raise HTTPException(status_code=400, detail="فقط PR تأییدشده قابل تبدیل به PO است")

    po = PurchaseOrder(
        organization_id=org_id,
        requisition_id=pr.id,
        material_id=pr.material_id,
        supplier_name=supplier_name,
        quantity=pr.quantity,
        order_date=date.today(),
        expected_receipt_date=expected_receipt_date,
        status=POStatus.open,
    )
    db.add(po)
    pr.status = PRStatus.converted_to_po
    db.commit()
    db.refresh(po)

    record_audit(db, org_id, current_user.id, "convert_pr_to_po", "PurchaseOrder", po.id)
    db.commit()
    return {"po_id": po.id}


@router.post("/purchase-orders/{po_id}/receive")
def receive_po(
    po_id: str,
    received_quantity: float,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    """ثبت دریافت کالا و محاسبه خودکار OTIF (On-Time-In-Full)."""
    from app.models.planning import InventoryIntake

    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id, PurchaseOrder.organization_id == org_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="یافت نشد")

    today = date.today()
    po.actual_receipt_date = today
    on_time = today <= po.expected_receipt_date
    in_full = received_quantity >= po.quantity
    po.otif_flag = on_time and in_full
    po.status = POStatus.received if in_full else POStatus.partially_received

    db.add(InventoryIntake(organization_id=org_id, material_id=po.material_id, on_hand_quantity=received_quantity))
    db.commit()

    record_audit(db, org_id, current_user.id, "receive_po", "PurchaseOrder", po.id,
                 after_value=json.dumps({"received": received_quantity, "otif": po.otif_flag}))
    db.commit()
    return {"otif": po.otif_flag, "status": po.status}


@router.get("/purchase-orders")
def list_purchase_orders(
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(PurchaseOrder).filter(PurchaseOrder.organization_id == org_id)
    if status_filter:
        query = query.filter(PurchaseOrder.status == status_filter)
    items = query.order_by(PurchaseOrder.order_date.desc()).all()
    return [
        {
            "id": p.id, "material_id": p.material_id, "supplier_name": p.supplier_name,
            "quantity": p.quantity, "expected_receipt_date": p.expected_receipt_date,
            "actual_receipt_date": p.actual_receipt_date, "status": p.status, "otif_flag": p.otif_flag,
        }
        for p in items
    ]


@router.get("/kpi/otif")
def get_otif_kpi(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    """KPI بخش ۵ پرامت: OTIF = تعداد سفارشات کامل و به‌موقع / کل سفارشات دریافت‌شده."""
    received = db.query(PurchaseOrder).filter(
        PurchaseOrder.organization_id == org_id, PurchaseOrder.actual_receipt_date.isnot(None)
    ).all()
    if not received:
        return {"otif_percent": None, "total_received": 0}
    otif_count = sum(1 for p in received if p.otif_flag)
    return {"otif_percent": round(otif_count / len(received) * 100, 1), "total_received": len(received)}


# ==================== Audit Trail ====================

@router.get("/audit-log")
def list_audit_log(
    entity_type: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.models.audit import AuditLog

    query = db.query(AuditLog).filter(AuditLog.organization_id == org_id)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    items = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": a.id, "user_id": a.user_id, "action": a.action, "entity_type": a.entity_type,
            "entity_id": a.entity_id, "note": a.note, "created_at": a.created_at,
        }
        for a in items
    ]
