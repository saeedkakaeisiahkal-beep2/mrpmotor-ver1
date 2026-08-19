from fastapi import APIRouter, Depends, Body
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id, get_current_user, require_role
from app.models.organization import User, UserRole

router = APIRouter(prefix="/api", tags=["enterprise"])


# ==================== KPI Dashboard (بخش ۵) ====================

@router.get("/kpi/executive-summary")
def kpi_executive_summary(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.kpi_dashboard import get_executive_kpi_summary

    return get_executive_kpi_summary(db, org_id)


@router.get("/kpi/days-of-supply")
def kpi_days_of_supply(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.kpi_dashboard import kpi_days_of_supply as _f

    return _f(db, org_id)


@router.get("/kpi/slow-moving")
def kpi_slow_moving(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.kpi_dashboard import kpi_slow_moving_obsolete

    return kpi_slow_moving_obsolete(db, org_id)


@router.get("/kpi/work-center-utilization")
def kpi_work_center_utilization(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.crp import calculate_crp

    return calculate_crp(db, org_id)


# ==================== Cycle Count ====================

@router.post("/cycle-counts/generate-due")
def generate_due_cycle_counts(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    _user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    from app.services.cycle_count_service import generate_due_cycle_counts as _f

    created = _f(db, org_id)
    return {"created": len(created)}


@router.get("/cycle-counts")
def list_cycle_counts(
    pending_only: bool = False,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.models.cycle_count import CycleCount

    query = db.query(CycleCount).filter(CycleCount.organization_id == org_id)
    if pending_only:
        query = query.filter(CycleCount.counted_qty.is_(None))
    items = query.order_by(CycleCount.count_date.desc()).all()
    return [
        {
            "id": c.id, "material_id": c.material_id, "count_date": c.count_date,
            "system_qty": c.system_qty, "counted_qty": c.counted_qty, "variance_percent": c.variance_percent,
        }
        for c in items
    ]


@router.post("/cycle-counts/{cycle_count_id}/submit")
def submit_cycle_count(
    cycle_count_id: str,
    counted_qty: float,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    _user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    from app.services.cycle_count_service import submit_cycle_count_result

    cc = submit_cycle_count_result(db, org_id, cycle_count_id, counted_qty)
    return {"variance_percent": cc.variance_percent}


# ==================== Sales Orders & Demand Forecast ====================

@router.post("/sales-orders")
def create_sales_order(
    product_id: str,
    order_quantity: float,
    requested_date: str,
    customer_name: str | None = None,
    priority: str = "normal",
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from datetime import date
    from app.models.demand import SalesOrder

    so = SalesOrder(
        organization_id=org_id, product_id=product_id, order_quantity=order_quantity,
        requested_date=date.fromisoformat(requested_date), customer_name=customer_name, priority=priority,
    )
    db.add(so)
    db.commit()
    db.refresh(so)
    return {"id": so.id}


@router.get("/sales-orders")
def list_sales_orders(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.demand import SalesOrder

    items = db.query(SalesOrder).filter(SalesOrder.organization_id == org_id).all()
    return [
        {"id": s.id, "product_id": s.product_id, "customer_name": s.customer_name,
         "order_quantity": s.order_quantity, "requested_date": s.requested_date, "status": s.status}
        for s in items
    ]


@router.post("/demand-forecast")
def create_demand_forecast(
    product_id: str,
    period_id: str,
    forecast_qty: float,
    forecast_source: str = "statistical",
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.models.demand import DemandForecast

    f = DemandForecast(
        organization_id=org_id, product_id=product_id, period_id=period_id,
        forecast_qty=forecast_qty, forecast_source=forecast_source,
    )
    db.add(f)
    db.commit()
    db.refresh(f)
    return {"id": f.id}


@router.post("/demand-forecast/{forecast_id}/actual")
def record_forecast_actual(
    forecast_id: str,
    actual_qty: float,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """ثبت مقدار واقعی پس از پایان دوره - برای محاسبه‌ی Forecast Accuracy/MAPE."""
    from app.models.demand import DemandForecast

    f = db.query(DemandForecast).filter(DemandForecast.id == forecast_id, DemandForecast.organization_id == org_id).first()
    if not f:
        return {"error": "یافت نشد"}
    f.actual_qty = actual_qty
    db.commit()
    return {"status": "saved"}


# ==================== Batch/Lot Traceability ====================

@router.post("/batch-lots")
def create_batch_lot(
    lot_number: str,
    quantity: float,
    material_id: str | None = None,
    product_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.models.traceability import BatchLot

    lot = BatchLot(organization_id=org_id, lot_number=lot_number, quantity=quantity,
                    material_id=material_id, product_id=product_id)
    db.add(lot)
    db.commit()
    db.refresh(lot)
    return {"id": lot.id}


@router.post("/batch-lots/consumption")
def record_batch_consumption(
    consumed_batch_id: str,
    produced_batch_id: str,
    quantity_consumed: float,
    work_order_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.models.traceability import BatchConsumption

    bc = BatchConsumption(
        organization_id=org_id, consumed_batch_id=consumed_batch_id, produced_batch_id=produced_batch_id,
        quantity_consumed=quantity_consumed, work_order_id=work_order_id,
    )
    db.add(bc)
    db.commit()
    return {"status": "recorded"}


@router.get("/batch-lots/{lot_id}/trace-forward")
def trace_forward(lot_id: str, db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    """اگر این بچ ماده اولیه مشکل داشت، این بچ‌های محصول نهایی تحت تأثیرند (Recall Management)."""
    from app.models.traceability import BatchConsumption, BatchLot

    consumptions = (
        db.query(BatchConsumption)
        .filter(BatchConsumption.organization_id == org_id, BatchConsumption.consumed_batch_id == lot_id)
        .all()
    )
    affected_lot_ids = {c.produced_batch_id for c in consumptions}
    affected_lots = db.query(BatchLot).filter(BatchLot.id.in_(affected_lot_ids)).all()
    return [{"lot_id": l.id, "lot_number": l.lot_number, "product_id": l.product_id} for l in affected_lots]


@router.get("/batch-lots/{lot_id}/trace-backward")
def trace_backward(lot_id: str, db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    """این بچ محصول از کدام بچ‌های ماده اولیه ساخته شده."""
    from app.models.traceability import BatchConsumption, BatchLot

    consumptions = (
        db.query(BatchConsumption)
        .filter(BatchConsumption.organization_id == org_id, BatchConsumption.produced_batch_id == lot_id)
        .all()
    )
    source_lot_ids = {c.consumed_batch_id for c in consumptions}
    source_lots = db.query(BatchLot).filter(BatchLot.id.in_(source_lot_ids)).all()
    return [{"lot_id": l.id, "lot_number": l.lot_number, "material_id": l.material_id} for l in source_lots]


# ==================== What-if Simulation (بخش ۶) ====================

@router.post("/whatif-simulation")
def whatif_simulation(
    mps_overrides: dict[str, float] | None = Body(default=None),
    lead_time_overrides: dict[str, int] | None = Body(default=None),
    on_hand_overrides: dict[str, float] | None = Body(default=None),
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.services.whatif_simulation import run_whatif_simulation

    return run_whatif_simulation(db, org_id, mps_overrides, lead_time_overrides, on_hand_overrides)


# ==================== Role-based Dashboard Views (بخش ۵ - سه View) ====================

@router.get("/dashboard/my-view")
def my_role_dashboard(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(get_current_user),
):
    """
    بر اساس نقش کاربر جاری، فقط داده‌ی مربوط به همان نقش را برمی‌گرداند
    (Progressive Disclosure - بخش ۶ پرامت).
    """
    if current_user.role == UserRole.production_planner:
        from app.services.crp import calculate_crp
        from app.models.production_execution import WorkOrder

        wo_count = db.query(WorkOrder).filter(WorkOrder.organization_id == org_id).count()
        return {"view": "production_planner", "capacity_load": calculate_crp(db, org_id), "work_order_count": wo_count}

    if current_user.role == UserRole.inventory_controller:
        from app.models.dashboard import InventoryStatusSnapshot
        from app.services.kpi_dashboard import kpi_otif, kpi_slow_moving_obsolete

        below_rop = db.query(InventoryStatusSnapshot).filter(
            InventoryStatusSnapshot.organization_id == org_id, InventoryStatusSnapshot.status == "below_rop"
        ).count()
        return {
            "view": "inventory_controller",
            "materials_below_rop": below_rop,
            "otif": kpi_otif(db, org_id),
            "slow_moving_top5": kpi_slow_moving_obsolete(db, org_id)[:5],
        }

    # mrp_controller / super_admin -> Executive View کامل
    from app.services.kpi_dashboard import get_executive_kpi_summary

    return {"view": "mrp_controller", **get_executive_kpi_summary(db, org_id)}


# ==================== Notifications (بخش ۴) ====================

@router.get("/notifications")
def list_notifications(
    unread_only: bool = False,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from app.models.notification import Notification

    query = db.query(Notification).filter(Notification.organization_id == org_id)
    if unread_only:
        query = query.filter(Notification.is_read == False)  # noqa: E712
    items = query.order_by(Notification.created_at.desc()).limit(200).all()
    return [
        {
            "id": n.id, "category": n.category, "severity": n.severity, "message": n.message,
            "entity_type": n.entity_type, "entity_id": n.entity_id, "is_read": n.is_read, "created_at": n.created_at,
        }
        for n in items
    ]


@router.post("/notifications/{notification_id}/mark-read")
def mark_notification_read(notification_id: str, db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.notification import Notification

    n = db.query(Notification).filter(Notification.id == notification_id, Notification.organization_id == org_id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"status": "ok"}


# ==================== Multi-Plant / Multi-Warehouse (بخش ۳.۱) ====================

@router.post("/plants")
def create_plant(code: str, name: str, db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.facilities import Plant

    p = Plant(organization_id=org_id, code=code, name=name)
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id}


@router.get("/plants")
def list_plants(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.facilities import Plant

    items = db.query(Plant).filter(Plant.organization_id == org_id).all()
    return [{"id": p.id, "code": p.code, "name": p.name} for p in items]


@router.post("/warehouses")
def create_warehouse(
    plant_id: str, code: str, name: str, location_type: str = "raw_material",
    db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id),
):
    from app.models.facilities import Warehouse

    w = Warehouse(organization_id=org_id, plant_id=plant_id, code=code, name=name, location_type=location_type)
    db.add(w)
    db.commit()
    db.refresh(w)
    return {"id": w.id}


@router.get("/warehouses")
def list_warehouses(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.facilities import Warehouse

    items = db.query(Warehouse).filter(Warehouse.organization_id == org_id).all()
    return [{"id": w.id, "plant_id": w.plant_id, "code": w.code, "name": w.name, "location_type": w.location_type} for w in items]


# ==================== Changeover Matrix + Production Schedule Board (بخش ۳.۴) ====================

@router.post("/changeover-matrix")
def set_changeover_time(
    work_center_id: str, from_product_id: str, to_product_id: str, changeover_time_minutes: float,
    db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id),
):
    from app.models.changeover import ChangeoverMatrix

    c = ChangeoverMatrix(
        organization_id=org_id, work_center_id=work_center_id, from_product_id=from_product_id,
        to_product_id=to_product_id, changeover_time_minutes=changeover_time_minutes,
    )
    db.add(c)
    db.commit()
    return {"status": "saved"}


@router.get("/production-schedule-board/{work_center_id}")
def get_production_schedule_board(
    work_center_id: str, db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id),
):
    """
    توالی Work Order های یک خط تولید (Gantt View بخش ۳.۴)، به‌همراه زمان تعویض (Changeover)
    محاسبه‌شده بین هر دو WO متوالی با محصول متفاوت.
    """
    from app.models.production_execution import WorkOrder
    from app.models.changeover import ChangeoverMatrix

    orders = (
        db.query(WorkOrder)
        .filter(WorkOrder.organization_id == org_id, WorkOrder.work_center_id == work_center_id)
        .order_by(WorkOrder.sequence_position.asc().nullslast(), WorkOrder.created_at.asc())
        .all()
    )
    changeovers = {
        (c.from_product_id, c.to_product_id): c.changeover_time_minutes
        for c in db.query(ChangeoverMatrix).filter(
            ChangeoverMatrix.organization_id == org_id, ChangeoverMatrix.work_center_id == work_center_id
        )
    }

    board = []
    for idx, wo in enumerate(orders):
        changeover_before = 0
        if idx > 0:
            prev_product = orders[idx - 1].product_id
            if prev_product != wo.product_id:
                changeover_before = changeovers.get((prev_product, wo.product_id), 0)

        board.append(
            {
                "work_order_id": wo.id, "product_id": wo.product_id, "quantity": wo.quantity,
                "status": wo.status, "scheduled_start": wo.scheduled_start, "scheduled_end": wo.scheduled_end,
                "changeover_before_minutes": changeover_before, "sequence_position": wo.sequence_position,
            }
        )
    return board


@router.post("/work-orders/{wo_id}/resequence")
def resequence_work_order(
    wo_id: str, new_position: float, db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.production_planner)),
):
    """
    جابجایی یک Work Order روی تخته زمان‌بندی (معادل Drag & Drop سمت بک‌اند - بخش ۳.۴).
    فرانت‌اند هنگام Drop شدن یک کارت، فقط موقعیت عددی جدید را می‌فرستد.
    """
    from app.models.production_execution import WorkOrder
    from app.models.audit import record_audit

    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id, WorkOrder.organization_id == org_id).first()
    if not wo:
        return {"error": "یافت نشد"}
    before = wo.sequence_position
    wo.sequence_position = new_position
    db.commit()

    record_audit(db, org_id, current_user.id, "resequence_work_order", "WorkOrder", wo.id,
                 before_value=str(before), after_value=str(new_position))
    db.commit()
    return {"status": "ok"}


# ==================== Webhook تنظیمات + Warehouse Balancing ====================

@router.post("/settings/notification-webhook")
def set_notification_webhook(
    webhook_url: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    _user: User = Depends(require_role(UserRole.mrp_controller)),
):
    from app.services.webhook_notifier import set_webhook_url

    set_webhook_url(db, org_id, webhook_url)
    return {"status": "saved"}


@router.get("/settings/notification-webhook")
def get_notification_webhook(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.webhook_notifier import get_webhook_url

    return {"webhook_url": get_webhook_url(db, org_id)}


@router.post("/settings/notification-webhook/test")
def test_notification_webhook(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.webhook_notifier import get_webhook_url, send_webhook

    url = get_webhook_url(db, org_id)
    if not url:
        return {"success": False, "reason": "webhook تنظیم نشده"}
    ok = send_webhook(url, "پیام تست از موتور MRP - اتصال Webhook با موفقیت برقرار است.")
    return {"success": ok}


@router.get("/warehouse-balance")
def get_warehouse_balance(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.services.warehouse_balancing import analyze_warehouse_balance

    return analyze_warehouse_balance(db, org_id)


@router.post("/warehouse-transfers")
def create_transfer(
    material_id: str, from_warehouse_id: str, to_warehouse_id: str, quantity: float,
    db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id),
    _user: User = Depends(require_role(UserRole.mrp_controller, UserRole.inventory_controller)),
):
    from app.services.warehouse_balancing import create_warehouse_transfer

    t = create_warehouse_transfer(db, org_id, material_id, from_warehouse_id, to_warehouse_id, quantity)
    return {"id": t.id}
