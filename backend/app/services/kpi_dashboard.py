"""
داشبورد KPI - بخش ۵ پرامت Enterprise (استاندارد Nestlé/Coca-Cola).
تمام فرمول‌های ذکرشده در پرامت، محاسبه‌شده از داده‌ی واقعی سیستم.
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Material
from app.models.planning import InventoryIntake, PlanningHorizon
from app.models.mrp import MrpResult, MrpRun
from app.models.production_execution import WorkOrder, WorkOrderStatus
from app.models.dashboard import InventoryStatusSnapshot


def _material_stock(db: Session, org_id: str, material_id: str) -> float:
    return sum(
        i.on_hand_quantity
        for i in db.query(InventoryIntake).filter(
            InventoryIntake.organization_id == org_id, InventoryIntake.material_id == material_id
        )
    )


def kpi_inventory_turnover(db: Session, org_id: str) -> dict:
    """Inventory Turnover = COGS / Average Inventory Value."""
    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    total_inv_value = sum((m.unit_cost or 0) * _material_stock(db, org_id, m.id) for m in materials)

    latest_run = db.query(MrpRun).filter(MrpRun.organization_id == org_id).order_by(MrpRun.started_at.desc()).first()
    if not latest_run or total_inv_value == 0:
        return {"inventory_turnover": None, "note": "داده کافی نیست"}

    annual_cogs = 0.0
    materials_by_id = {m.id: m for m in materials}
    first_year_periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .limit(12)
        .all()
    )
    first_year_period_ids = {p.id for p in first_year_periods}
    for r in db.query(MrpResult).filter(
        MrpResult.run_id == latest_run.id, MrpResult.organization_id == org_id,
        MrpResult.period_id.in_(first_year_period_ids),
    ):
        material = materials_by_id.get(r.material_id)
        if material:
            annual_cogs += r.gross_requirement * (material.unit_cost or 0)

    return {"inventory_turnover": round(annual_cogs / total_inv_value, 2) if total_inv_value else None}


def kpi_days_of_supply(db: Session, org_id: str) -> list[dict]:
    """DOS = Onhand Qty / Avg Daily Usage - از آخرین Snapshot موجودی."""
    latest = (
        db.query(InventoryStatusSnapshot)
        .filter(InventoryStatusSnapshot.organization_id == org_id)
        .order_by(InventoryStatusSnapshot.created_at.desc())
        .first()
    )
    if not latest:
        return []
    snapshots = (
        db.query(InventoryStatusSnapshot)
        .filter(InventoryStatusSnapshot.organization_id == org_id, InventoryStatusSnapshot.run_id == latest.run_id)
        .all()
    )
    return [{"material_id": s.material_id, "days_of_supply": s.coverage_days} for s in snapshots]


def kpi_forecast_accuracy(db: Session, org_id: str) -> dict:
    """Forecast Accuracy = 1 − MAPE = 1 − (|Forecast−Actual| / Actual)."""
    from app.models.demand import DemandForecast

    forecasts = (
        db.query(DemandForecast)
        .filter(DemandForecast.organization_id == org_id, DemandForecast.actual_qty.isnot(None))
        .all()
    )
    if not forecasts:
        return {"forecast_accuracy_percent": None, "mape_percent": None, "sample_size": 0}

    errors = [abs(f.forecast_qty - f.actual_qty) / f.actual_qty for f in forecasts if f.actual_qty]
    mape = sum(errors) / len(errors) * 100 if errors else None
    return {
        "forecast_accuracy_percent": round(100 - mape, 1) if mape is not None else None,
        "mape_percent": round(mape, 1) if mape is not None else None,
        "sample_size": len(forecasts),
    }


def kpi_schedule_adherence(db: Session, org_id: str) -> dict:
    """Schedule Adherence = WO تکمیل‌شده طبق زمان‌بندی / کل WO."""
    all_wo = db.query(WorkOrder).filter(WorkOrder.organization_id == org_id).all()
    completed = [w for w in all_wo if w.status in (WorkOrderStatus.completed, WorkOrderStatus.closed)]
    if not completed:
        return {"schedule_adherence_percent": None, "total_completed": 0}

    on_schedule = sum(
        1 for w in completed
        if w.scheduled_end and w.actual_end and w.actual_end <= w.scheduled_end
    )
    return {
        "schedule_adherence_percent": round(on_schedule / len(completed) * 100, 1),
        "total_completed": len(completed),
    }


def kpi_work_center_utilization(db: Session, org_id: str) -> list[dict]:
    """Line/Work Center Utilization - از CRP."""
    from app.services.crp import calculate_crp

    return calculate_crp(db, org_id)


def kpi_fill_rate(db: Session, org_id: str) -> dict:
    """Fill Rate = مقدار تحویل‌شده / مقدار درخواستی - از SalesOrder."""
    from app.models.demand import SalesOrder, SOStatus

    orders = db.query(SalesOrder).filter(SalesOrder.organization_id == org_id).all()
    if not orders:
        return {"fill_rate_percent": None}
    shipped_qty = sum(o.order_quantity for o in orders if o.status == SOStatus.shipped)
    total_qty = sum(o.order_quantity for o in orders)
    return {"fill_rate_percent": round(shipped_qty / total_qty * 100, 1) if total_qty else None}


def kpi_slow_moving_obsolete(db: Session, org_id: str) -> list[dict]:
    """Slow-moving & Obsolete Value - موادی که مدت طولانی مصرف نداشته‌اند."""
    from app.services.inventory_dashboard import average_daily_consumption

    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    avg_daily = average_daily_consumption(db, org_id)

    result = []
    for m in materials:
        stock = _material_stock(db, org_id, m.id)
        daily_rate = avg_daily.get(m.id, 0.0)
        if stock <= 0:
            continue
        if daily_rate == 0:
            days_since_movement = 9999
            risk = "obsolete"
        else:
            days_since_movement = round(stock / daily_rate)
            risk = "slow_moving" if days_since_movement > 180 else "normal"

        if risk != "normal":
            result.append(
                {
                    "material_id": m.id,
                    "material_code": m.code,
                    "days_since_last_movement_est": days_since_movement,
                    "book_value": round(stock * (m.unit_cost or 0), 2),
                    "risk_category": risk,
                }
            )
    return sorted(result, key=lambda x: x["book_value"], reverse=True)


def kpi_exception_aging(db: Session, org_id: str) -> dict:
    """MRP Exception Aging = تعداد Action Message های باز، به تفکیک نوع."""
    latest_run = db.query(MrpRun).filter(MrpRun.organization_id == org_id).order_by(MrpRun.started_at.desc()).first()
    if not latest_run:
        return {}
    results = db.query(MrpResult).filter(MrpResult.run_id == latest_run.id, MrpResult.action_code.isnot(None)).all()
    counts: dict[str, int] = defaultdict(int)
    for r in results:
        counts[r.action_code] += 1
    return dict(counts)


def kpi_abc_xyz_matrix(db: Session, org_id: str) -> dict:
    """ماتریس ترکیبی ABC × XYZ - تعداد مواد در هر خانه."""
    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    matrix: dict[str, int] = defaultdict(int)
    for m in materials:
        if m.abc_class and m.xyz_class:
            matrix[f"{m.abc_class}{m.xyz_class}"] += 1
    return dict(matrix)


def kpi_otif(db: Session, org_id: str) -> dict:
    from app.models.procurement import PurchaseOrder

    received = db.query(PurchaseOrder).filter(
        PurchaseOrder.organization_id == org_id, PurchaseOrder.actual_receipt_date.isnot(None)
    ).all()
    if not received:
        return {"otif_percent": None, "total_received": 0}
    otif_count = sum(1 for p in received if p.otif_flag)
    return {"otif_percent": round(otif_count / len(received) * 100, 1), "total_received": len(received)}


def get_executive_kpi_summary(db: Session, org_id: str) -> dict:
    """View ۱ بخش ۵: Executive View - خلاصه همه KPI ها در یک پاسخ."""
    return {
        "inventory_turnover": kpi_inventory_turnover(db, org_id),
        "forecast_accuracy": kpi_forecast_accuracy(db, org_id),
        "schedule_adherence": kpi_schedule_adherence(db, org_id),
        "fill_rate": kpi_fill_rate(db, org_id),
        "exception_aging": kpi_exception_aging(db, org_id),
        "abc_xyz_matrix": kpi_abc_xyz_matrix(db, org_id),
        "otif": kpi_otif(db, org_id),
    }
