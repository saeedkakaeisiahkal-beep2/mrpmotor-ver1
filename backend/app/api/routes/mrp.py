from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id, get_current_user, require_role
from app.models.organization import User, UserRole
from app.models.mrp import MrpRun, MrpResult, ExceptionMessage
from app.services.mrp_engine import run_mrp
from app.services.classification import classify_abc_xyz
from app.services.pegging import build_pegging
from app.services.purchasing import generate_purchase_releases, generate_reschedule_recommendations
from app.services.production_capability import generate_producible_quantities, generate_production_constraint_summary
from app.services.inventory_dashboard import generate_inventory_status_snapshot
from app.services.daily_production import generate_daily_production_plan
from app.services.critical_coverage import generate_critical_daily_coverage
from app.services.notification_engine import generate_notifications_for_run
from app.services.webhook_notifier import dispatch_pending_critical_notifications

router = APIRouter(prefix="/api/mrp", tags=["mrp"])


@router.post("/run")
def trigger_mrp_run(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
    current_user: User = Depends(require_role(UserRole.mrp_controller, UserRole.production_planner)),
):
    """
    اجرای کامل موتور MRP برای سازمان جاری: Netting ماهانه غلتان + Pegging +
    رهاسازی سفارش خرید + توصیه Reschedule، همه در یک run واحد.
    """
    classify_abc_xyz(db, org_id)
    run = run_mrp(db, org_id, triggered_by_user_id=current_user.id)
    build_pegging(db, org_id, run)
    generate_purchase_releases(db, org_id, run)
    generate_reschedule_recommendations(db, org_id, run)
    generate_producible_quantities(db, org_id, run)
    generate_production_constraint_summary(db, org_id, run)
    generate_inventory_status_snapshot(db, org_id, run)
    generate_daily_production_plan(db, org_id)
    generate_critical_daily_coverage(db, org_id, run)
    notification_count = generate_notifications_for_run(db, org_id, run)
    webhook_result = dispatch_pending_critical_notifications(db, org_id)

    return {
        "run_id": run.id,
        "status": run.status,
        "duration_seconds": run.duration_seconds,
        "notifications_generated": notification_count,
        "webhook_dispatch": webhook_result,
    }


@router.get("/runs")
def list_runs(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    runs = (
        db.query(MrpRun)
        .filter(MrpRun.organization_id == org_id)
        .order_by(MrpRun.started_at.desc())
        .limit(20)
        .all()
    )
    return [
        {"id": r.id, "status": r.status, "started_at": r.started_at, "duration_seconds": r.duration_seconds}
        for r in runs
    ]


@router.get("/runs/{run_id}/results")
def get_run_results(
    run_id: str,
    material_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(MrpResult).filter(MrpResult.run_id == run_id, MrpResult.organization_id == org_id)
    if material_id:
        query = query.filter(MrpResult.material_id == material_id)
    results = query.all()
    return [
        {
            "material_id": r.material_id,
            "period_id": r.period_id,
            "gross_requirement": r.gross_requirement,
            "scheduled_receipts": r.scheduled_receipts,
            "projected_on_hand": r.projected_on_hand,
            "net_requirement": r.net_requirement,
            "planned_order_receipt": r.planned_order_receipt,
            "planned_order_release": r.planned_order_release,
            "coverage_status": r.coverage_status,
        }
        for r in results
    ]


@router.get("/exceptions")
def list_exceptions(
    severity: str | None = None,
    category: str | None = None,
    is_resolved: bool | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(ExceptionMessage).filter(ExceptionMessage.organization_id == org_id)
    if severity:
        query = query.filter(ExceptionMessage.severity == severity)
    if category:
        query = query.filter(ExceptionMessage.category == category)
    if is_resolved is not None:
        query = query.filter(ExceptionMessage.is_resolved == (1 if is_resolved else 0))

    items = query.order_by(ExceptionMessage.created_at.desc()).limit(500).all()
    return [
        {
            "id": e.id,
            "material_id": e.material_id,
            "severity": e.severity,
            "category": e.category,
            "message": e.message,
            "is_resolved": bool(e.is_resolved),
            "created_at": e.created_at,
        }
        for e in items
    ]
