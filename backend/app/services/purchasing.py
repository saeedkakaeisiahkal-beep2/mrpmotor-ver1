"""
دو ماژول خروجی نهایی موتور MRP:
1. رهاسازی سفارش خرید (Purchase Order Release) - معادل شیت «رهاسازی_سفارش_خرید»
2. Reschedule توصیه سفارشات باز - معادل شیت «Reschedule_توصیه_سفارشات_باز»
"""

from datetime import timedelta
from sqlalchemy.orm import Session

from app.models.materials import Material
from app.models.planning import PlanningHorizon, IncomingOrder
from app.models.mrp import MrpRun, MrpResult
from app.models.advanced import PurchaseOrderRelease, RescheduleRecommendation


def generate_purchase_releases(db: Session, org_id: str, run: MrpRun) -> list[PurchaseOrderRelease]:
    """
    از روی planned_order_receipt در MrpResult، تاریخ نیاز به رهاسازی سفارش را با
    عقب‌انداختن due_date به اندازه lead_time_days محاسبه می‌کند.
    """
    results = (
        db.query(MrpResult)
        .filter(MrpResult.run_id == run.id, MrpResult.organization_id == org_id, MrpResult.planned_order_receipt > 0)
        .all()
    )
    materials_by_id = {m.id: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}
    periods_by_id = {p.id: p for p in db.query(PlanningHorizon).filter(PlanningHorizon.organization_id == org_id).all()}

    releases = []
    for r in results:
        material = materials_by_id.get(r.material_id)
        period = periods_by_id.get(r.period_id)
        if not material or not period or not material.is_purchased:
            continue

        due_date = period.period_start
        release_date = due_date - timedelta(days=material.lead_time_days or 0)

        release = PurchaseOrderRelease(
            organization_id=org_id,
            run_id=run.id,
            material_id=material.id,
            release_date=release_date,
            due_date=due_date,
            recommended_quantity=r.planned_order_receipt,
            status="pending",
        )
        db.add(release)
        releases.append(release)

    db.commit()
    return releases


def generate_reschedule_recommendations(db: Session, org_id: str, run: MrpRun) -> list[RescheduleRecommendation]:
    """
    سفارشات باز فعلی را با نیاز واقعی محاسبه‌شده مقایسه می‌کند:
    اگر due_date فعلی زودتر از نیاز واقعی باشد -> postpone (عقب‌انداختن)
    اگر due_date فعلی دیرتر از نیاز واقعی باشد و کمبود وجود دارد -> expedite (جلوانداختن)
    """
    open_orders = (
        db.query(IncomingOrder)
        .filter(IncomingOrder.organization_id == org_id, IncomingOrder.status == "open", IncomingOrder.material_id.isnot(None))
        .all()
    )
    results_by_material_period = {
        (r.material_id, r.period_id): r
        for r in db.query(MrpResult).filter(MrpResult.run_id == run.id, MrpResult.organization_id == org_id).all()
    }
    periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .all()
    )

    recommendations = []
    for order in open_orders:
        matching_period = next(
            (p for p in periods if order.due_date and p.period_start <= order.due_date <= p.period_end), None
        )
        if not matching_period:
            continue

        result = results_by_material_period.get((order.material_id, matching_period.id))
        if not result:
            continue

        recommended_due_date = order.due_date
        action = None
        reason = None

        if result.coverage_status == "shortage":
            # کمبود در همین دوره -> نیاز به جلوانداختن این سفارش به ابتدای دوره
            recommended_due_date = matching_period.period_start
            if recommended_due_date < order.due_date:
                action = "expedite"
                reason = "کمبود پیش‌بینی‌شده در این دوره - نیاز به جلوانداختن سفارش"
        elif result.coverage_status == "excess":
            # مازاد موجودی -> می‌توان سفارش را عقب انداخت
            recommended_due_date = matching_period.period_end
            if recommended_due_date > order.due_date:
                action = "postpone"
                reason = "موجودی مازاد پیش‌بینی‌شده - امکان عقب‌انداختن سفارش"

        if action:
            days_delta = (recommended_due_date - order.due_date).days
            rec = RescheduleRecommendation(
                organization_id=org_id,
                run_id=run.id,
                incoming_order_id=order.id,
                current_due_date=order.due_date,
                recommended_due_date=recommended_due_date,
                action=action,
                days_delta=days_delta,
                reason=reason,
            )
            db.add(rec)
            recommendations.append(rec)

    db.commit()
    return recommendations
