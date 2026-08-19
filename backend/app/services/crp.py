"""
Capacity Requirements Planning (CRP) - بخش ۳.۴ پرامت.
بار کاری هر Work Center را از روی Work Order های زمان‌بندی‌شده (یا برنامه‌ریزی‌شده)
محاسبه می‌کند و با ظرفیت موجود مقایسه می‌کند تا Overload شناسایی شود.
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.production_execution import WorkCenter, RoutingOperation, WorkOrder
from app.models.planning import PlanningHorizon


def calculate_crp(db: Session, org_id: str) -> list[dict]:
    work_centers = db.query(WorkCenter).filter(WorkCenter.organization_id == org_id).all()
    routing_by_product: dict[str, list[RoutingOperation]] = defaultdict(list)
    for r in db.query(RoutingOperation).filter(RoutingOperation.organization_id == org_id).all():
        routing_by_product[r.product_id].append(r)

    work_orders = (
        db.query(WorkOrder)
        .filter(WorkOrder.organization_id == org_id, WorkOrder.status.in_(["released", "in_progress"]))
        .all()
    )

    # افق بازه: ماه جاری (اولین PlanningHorizon) به‌عنوان پیش‌فرض بازه‌ی محاسبه‌ی بار کاری
    current_period = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .first()
    )
    period_label = current_period.period_label if current_period else "دوره جاری"

    required_hours: dict[str, float] = defaultdict(float)
    for wo in work_orders:
        ops = routing_by_product.get(wo.product_id, [])
        if wo.work_center_id:
            ops = [o for o in ops if o.work_center_id == wo.work_center_id] or ops
        for op in ops:
            minutes = op.setup_time_minutes + (op.run_time_per_unit_minutes * wo.quantity)
            required_hours[op.work_center_id] += minutes / 60.0

    result = []
    for wc in work_centers:
        available = wc.capacity_per_shift_hours * wc.shifts_per_day * (wc.efficiency_percent / 100.0) * 30
        required = required_hours.get(wc.id, 0.0)
        load_pct = round((required / available * 100), 1) if available > 0 else 0
        result.append(
            {
                "work_center_id": wc.id,
                "work_center_code": wc.code,
                "period": period_label,
                "available_capacity_hours": round(available, 1),
                "required_capacity_hours": round(required, 1),
                "load_percent": load_pct,
                "overload_flag": load_pct > 100,
            }
        )
    return result
