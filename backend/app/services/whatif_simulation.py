"""
What-if Simulation - بخش ۶ پرامت Enterprise (استاندارد پیشرفته S&OP).
اجرای موتور MRP روی یک سناریوی فرضی (تغییر MPS، Lead Time، یا موجودی اولیه یک یا چند
ماده) بدون commit نهایی به دیتابیس - برای اینکه MRP Controller بتواند قبل از تصمیم
واقعی، اثر یک تغییر را ببیند.

پیاده‌سازی: از منطق واقعی run_mrp.explode_bom_demand و apply_lot_sizing استفاده می‌کند
اما override های سناریو را قبل از محاسبه اعمال می‌کند و هیچ رکوردی در دیتابیس نمی‌نویسد؛
فقط نتیجه را در پاسخ API برمی‌گرداند (in-memory only).
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Material
from app.models.planning import PlanningHorizon, InventoryIntake, IncomingOrder
from app.services.mrp_engine import (
    explode_bom_demand,
    calc_safety_stock,
    apply_lot_sizing,
    get_org_service_level_z,
)


def run_whatif_simulation(
    db: Session,
    org_id: str,
    mps_overrides: dict[str, float] | None = None,   # {product_id: quantity} برای دوره اول
    lead_time_overrides: dict[str, int] | None = None,  # {material_id: days}
    on_hand_overrides: dict[str, float] | None = None,   # {material_id: qty}
) -> dict:
    """
    اجرای یک نسخه‌ی سبک از موتور MRP با override های سناریو، فقط برای دوره‌ی جاری و
    ۳ دوره‌ی بعدی (برای سرعت پاسخ تعاملی)، بدون نوشتن هیچ رکوردی در دیتابیس.
    """
    mps_overrides = mps_overrides or {}
    lead_time_overrides = lead_time_overrides or {}
    on_hand_overrides = on_hand_overrides or {}

    periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .limit(4)
        .all()
    )
    if not periods:
        return {"error": "افق برنامه‌ریزی یافت نشد"}

    materials = db.query(Material).filter(Material.organization_id == org_id).all()
    gross_req = explode_bom_demand(db, org_id, periods)

    # اعمال override تقاضا روی دوره اول (شبیه‌سازی تغییر MPS)
    if mps_overrides:
        first_period_id = periods[0].id
        for material_id, extra_qty in mps_overrides.items():
            gross_req.setdefault(material_id, defaultdict(float))
            gross_req[material_id][first_period_id] = gross_req[material_id].get(first_period_id, 0) + extra_qty

    scheduled_receipts: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for order in db.query(IncomingOrder).filter(
        IncomingOrder.organization_id == org_id, IncomingOrder.status == "open", IncomingOrder.material_id.isnot(None)
    ):
        for p in periods:
            if order.due_date and p.period_start <= order.due_date <= p.period_end:
                scheduled_receipts[order.material_id][p.id] += order.quantity
                break

    on_hand_start: dict[str, float] = defaultdict(float)
    for intake in db.query(InventoryIntake).filter(InventoryIntake.organization_id == org_id):
        if intake.material_id:
            on_hand_start[intake.material_id] += intake.on_hand_quantity
    for material_id, override_qty in on_hand_overrides.items():
        on_hand_start[material_id] = override_qty

    org_z = get_org_service_level_z(db, org_id)
    output = []

    for material in materials:
        if material.id not in gross_req and material.id not in on_hand_overrides:
            continue  # فقط موادی که در سناریو یا BOM تحت تأثیرند را برگردان (سرعت پاسخ)

        effective_lead_time = lead_time_overrides.get(material.id, material.lead_time_days)
        projected = on_hand_start.get(material.id, 0.0)
        ss = material.safety_stock or calc_safety_stock(
            material.service_level_z or org_z, material.demand_std_dev, effective_lead_time
        )

        period_results = []
        for period in periods:
            gr = gross_req.get(material.id, {}).get(period.id, 0.0)
            sr = scheduled_receipts.get(material.id, {}).get(period.id, 0.0)
            available_before_order = projected + sr - gr
            net_requirement = max(0.0, ss - available_before_order)
            planned_receipt = apply_lot_sizing(material, net_requirement, [])
            projected = available_before_order + planned_receipt

            status = "shortage" if projected < ss else ("excess" if ss > 0 and projected > ss * 3 else "ok")
            period_results.append(
                {
                    "period_label": period.period_label,
                    "gross_requirement": round(gr, 2),
                    "projected_on_hand": round(projected, 2),
                    "net_requirement": round(net_requirement, 2),
                    "planned_order_receipt": round(planned_receipt, 2),
                    "status": status,
                }
            )

        output.append({"material_id": material.id, "material_code": material.code, "periods": period_results})

    return {"simulated": True, "committed": False, "results": output}
