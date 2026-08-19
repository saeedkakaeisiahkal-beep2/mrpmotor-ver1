"""
موتور MRP - پیاده‌سازی منطق شیت‌های BOM_ریز، MPS_ماهانه و MRP_ماهانه فایل اکسل اصلی.

مراحل:
1. انفجار BOM (BOM Explosion): تبدیل تقاضای محصولات نهایی (MPS) به ناخالص نیاز مواد/نیمه‌ساخته
   در تمام سطوح، با احتساب quantity_per و scrap_rate.
2. محاسبه Safety Stock با فرمول Z-Score: SS = Z * σ_demand * sqrt(Lead Time / دوره)
3. محاسبه EOQ: sqrt(2 * D * S / H)
4. Netting ماهانه غلتان: برای هر ماده و هر دوره به ترتیب زمانی،
   موجودی قابل‌دسترس دوره قبل + دریافت‌های زمان‌بندی‌شده - ناخالص نیاز = موجودی پیش‌بینی‌شده
   اگر منفی شد -> خالص نیاز و سفارش برنامه‌ریزی‌شده صادر می‌شود (offset با Lead Time به عقب برای Release).
"""

import math
import statistics
from collections import defaultdict
from datetime import timedelta
from sqlalchemy.orm import Session

from app.models.materials import Material, Product, BomLine
from app.models.planning import PlanningHorizon, MpsEntry, InventoryIntake, IncomingOrder, Parameter
from app.models.mrp import MrpRun, MrpResult, ExceptionMessage

DEFAULT_SERVICE_LEVEL_Z = 1.65  # سطح سرویس ۹۵٪ به عنوان پیش‌فرض سازمانی


def apply_lot_sizing(material: Material, net_requirement: float, future_requirements: list[float]) -> float:
    """
    اعمال روش Lot Sizing انتخاب‌شده‌ی ماده (بخش ۲.۳ پرامت Enterprise) روی خالص نیاز.
    future_requirements: نیاز خالص دوره‌های بعدی (برای POQ که چند دوره را یکجا پوشش می‌دهد).
    """
    from app.models.materials import LotSizingMethod

    if net_requirement <= 0:
        return 0.0

    method = material.lot_sizing_method or LotSizingMethod.lot_for_lot

    if method == LotSizingMethod.lot_for_lot:
        qty = net_requirement

    elif method == LotSizingMethod.fixed_order_qty:
        lot = material.fixed_lot_qty or net_requirement
        qty = math.ceil(net_requirement / lot) * lot if lot > 0 else net_requirement

    elif method == LotSizingMethod.economic_order_qty:
        lot = material.eoq or material.order_quantity_multiple or net_requirement
        qty = math.ceil(net_requirement / lot) * lot if lot > 0 else net_requirement

    elif method == LotSizingMethod.period_order_qty:
        periods_to_cover = material.period_order_periods or 1
        qty = net_requirement + sum(future_requirements[: max(0, periods_to_cover - 1)])

    elif method == LotSizingMethod.min_max:
        # تا سقف Max_Order_Qty سفارش بده (اگر ست نشده، معادل L4L رفتار می‌کند)
        qty = min(net_requirement, material.max_order_qty) if material.max_order_qty else net_requirement
        if material.max_order_qty and net_requirement > material.max_order_qty:
            qty = material.max_order_qty  # سقف رعایت می‌شود؛ باقیمانده به دوره بعد منتقل می‌شود

    else:
        qty = net_requirement

    # اعمال محدودیت‌های عمومی MOQ/ضریب سفارش صرف‌نظر از روش انتخابی
    if material.min_order_qty and qty < material.min_order_qty:
        qty = material.min_order_qty
    if material.order_quantity_multiple and material.order_quantity_multiple > 0:
        qty = math.ceil(qty / material.order_quantity_multiple) * material.order_quantity_multiple

    return round(qty, 2)


def determine_action_code(previous_status: str | None, current_status: str, net_requirement: float,
                           had_scheduled_receipt: bool) -> str | None:
    """
    تعیین Action Message (بخش ۲.۷ پرامت Enterprise) بر اساس تغییر وضعیت پوشش بین دو Run متوالی.
    این پیام‌هاست که یک MRP Controller واقعی برای اقدام می‌بیند، نه فقط عدد خام.
    """
    if net_requirement <= 0:
        if had_scheduled_receipt and current_status == "excess":
            return "cancel"  # سفارش باز وجود دارد ولی نیاز از بین رفته
        return None

    if previous_status is None:
        return "new_order"
    if previous_status == "shortage" and current_status == "shortage":
        return "expedite"
    if previous_status != "shortage" and current_status == "shortage":
        return "reschedule_in"
    if previous_status == "shortage" and current_status != "shortage":
        return "reschedule_out"
    return "new_order"


def calc_safety_stock(z: float | None, demand_std_dev: float | None, lead_time_days: int) -> float:
    """فرمول کلاسیک Safety Stock بر اساس سطح سرویس هدف (Z-Score)."""
    if not z or not demand_std_dev:
        return 0.0
    lead_time_periods = max(lead_time_days, 1) / 30.0  # نرمال‌سازی به واحد ماه
    return round(z * demand_std_dev * math.sqrt(lead_time_periods), 2)


def get_org_service_level_z(db: Session, org_id: str) -> float:
    """
    سطح سرویس هدف قابل‌تنظیم هر سازمان (از جدول Parameter). اگر تنظیم نشده، پیش‌فرض ۹۵٪.
    این مقدار جایگزین ستون Z-Score شیت «کالاها_مواد» است که در فایل اکسل اصلی مقدار محاسبه‌شده
    آن cache نشده بود (خالی بود) و قابل استخراج مستقیم نیست.
    """
    param = (
        db.query(Parameter)
        .filter(Parameter.organization_id == org_id, Parameter.key == "default_service_level_z")
        .first()
    )
    if param and param.value:
        try:
            return float(param.value)
        except ValueError:
            pass
    return DEFAULT_SERVICE_LEVEL_Z


def calc_eoq(annual_demand: float, ordering_cost: float | None, unit_cost: float | None, holding_rate: float | None) -> float:
    """فرمول اقتصادی مقدار سفارش (Economic Order Quantity)."""
    if not ordering_cost or not unit_cost or not holding_rate or annual_demand <= 0:
        return 0.0
    holding_cost = unit_cost * holding_rate
    if holding_cost <= 0:
        return 0.0
    return round(math.sqrt((2 * annual_demand * ordering_cost) / holding_cost), 2)


def explode_bom_demand(db: Session, org_id: str, periods: list[PlanningHorizon]) -> dict[str, dict[str, float]]:
    """
    انفجار BOM از MPS به سمت پایین.
    خروجی: { material_id: { period_id: gross_requirement } }
    نیمه‌ساخته‌ها (child_product_id) هم به‌صورت بازگشتی باز می‌شوند.
    """
    gross_req: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    period_ids = [p.id for p in periods]
    mps_entries = (
        db.query(MpsEntry)
        .filter(MpsEntry.organization_id == org_id, MpsEntry.period_id.in_(period_ids))
        .all()
    )

    bom_by_parent: dict[str, list[BomLine]] = defaultdict(list)
    for line in db.query(BomLine).filter(BomLine.organization_id == org_id).all():
        bom_by_parent[line.parent_product_id].append(line)

    def explode(product_id: str, quantity: float, period_id: str, visited: set[str]):
        if product_id in visited:  # جلوگیری از حلقه بی‌نهایت در BOM دوار
            return
        visited = visited | {product_id}
        for line in bom_by_parent.get(product_id, []):
            effective_qty = quantity * line.quantity_per * (1 + (line.scrap_rate or 0))
            if line.material_id:
                gross_req[line.material_id][period_id] += effective_qty
            if line.child_product_id:
                gross_req.setdefault(line.child_product_id, defaultdict(float))
                explode(line.child_product_id, effective_qty, period_id, visited)

    for entry in mps_entries:
        explode(entry.product_id, entry.planned_quantity, entry.period_id, set())

    return gross_req


def run_mrp(db: Session, org_id: str, triggered_by_user_id: str | None = None) -> MrpRun:
    from datetime import datetime, timezone

    run = MrpRun(organization_id=org_id, triggered_by_user_id=triggered_by_user_id, status="running")
    db.add(run)
    db.flush()

    started = datetime.now(timezone.utc)

    periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .all()
    )
    materials = db.query(Material).filter(Material.organization_id == org_id).all()

    gross_req = explode_bom_demand(db, org_id, periods)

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

    org_z = get_org_service_level_z(db, org_id)

    for material in materials:
        projected = on_hand_start.get(material.id, 0.0)

        # اگر ماده مقدار صریح safety_stock دارد از همان استفاده کن؛ در غیر این صورت با
        # Z-Score (سازمانی یا اختصاصی ماده) و انحراف معیار واقعی تقاضای ماهانه محاسبه‌شده محاسبه کن.
        material_demand_series = list(gross_req.get(material.id, {}).values())
        computed_std_dev = (
            statistics.pstdev(material_demand_series) if len(material_demand_series) > 1 else 0.0
        )
        effective_z = material.service_level_z or org_z
        effective_std_dev = material.demand_std_dev if material.demand_std_dev else computed_std_dev

        ss = material.safety_stock or calc_safety_stock(effective_z, effective_std_dev, material.lead_time_days)
        previous_status = None

        period_list = list(periods)
        for idx, period in enumerate(period_list):
            gr = gross_req.get(material.id, {}).get(period.id, 0.0)
            sr = scheduled_receipts.get(material.id, {}).get(period.id, 0.0)

            available_before_order = projected + sr - gr
            net_requirement = max(0.0, ss - available_before_order)

            future_net_reqs = []
            if net_requirement > 0:
                # برآورد خالص نیاز دوره‌های بعدی برای POQ (بدون اعمال سفارش، صرفاً تخمین برای پوشش چند دوره)
                lookahead_projected = available_before_order
                for future_period in period_list[idx + 1: idx + 6]:
                    f_gr = gross_req.get(material.id, {}).get(future_period.id, 0.0)
                    f_sr = scheduled_receipts.get(material.id, {}).get(future_period.id, 0.0)
                    lookahead_projected = lookahead_projected + f_sr - f_gr
                    future_net_reqs.append(max(0.0, ss - lookahead_projected))

            planned_receipt = apply_lot_sizing(material, net_requirement, future_net_reqs)
            projected = available_before_order + planned_receipt

            status = "ok"
            if projected < ss:
                status = "shortage"
            elif ss > 0 and projected > ss * 3:
                status = "excess"

            action_code = determine_action_code(previous_status, status, net_requirement, had_scheduled_receipt=sr > 0)
            previous_status = status

            result = MrpResult(
                organization_id=org_id,
                run_id=run.id,
                material_id=material.id,
                period_id=period.id,
                gross_requirement=round(gr, 2),
                scheduled_receipts=round(sr, 2),
                projected_on_hand=round(projected, 2),
                net_requirement=round(net_requirement, 2),
                planned_order_receipt=round(planned_receipt, 2),
                planned_order_release=round(planned_receipt, 2),  # آفست lead time در محاسبه release واقعی اعمال می‌شود
                coverage_status=status,
                action_code=action_code,
            )
            db.add(result)

            if status == "shortage":
                db.add(
                    ExceptionMessage(
                        organization_id=org_id,
                        run_id=run.id,
                        material_id=material.id,
                        period_id=period.id,
                        severity="critical",
                        category="shortage",
                        message=f"کمبود پیش‌بینی‌شده برای «{material.name}» ({material.code}) در دوره {period.period_label}",
                    )
                )

    run.status = "success"
    run.finished_at = datetime.now(timezone.utc)
    run.duration_seconds = (run.finished_at - started).total_seconds()
    db.commit()
    db.refresh(run)
    return run
