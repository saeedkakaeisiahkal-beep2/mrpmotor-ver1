from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id
from app.models.advanced import (
    AbcXyzClassification,
    PeggingRecord,
    PurchaseOrderRelease,
    RescheduleRecommendation,
)
from app.models.production import ProducibleQuantity, ProductionConstraintSummary

router = APIRouter(prefix="/api", tags=["advanced-modules"])


@router.get("/classification")
def get_classification(
    abc_class: str | None = None,
    xyz_class: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(AbcXyzClassification).filter(AbcXyzClassification.organization_id == org_id)
    if abc_class:
        query = query.filter(AbcXyzClassification.abc_class == abc_class.upper())
    if xyz_class:
        query = query.filter(AbcXyzClassification.xyz_class == xyz_class.upper())
    items = query.order_by(AbcXyzClassification.cumulative_percentage).all()
    return [
        {
            "material_id": i.material_id,
            "abc_class": i.abc_class,
            "xyz_class": i.xyz_class,
            "combined_class": i.combined_class,
            "annual_usage_value": i.annual_usage_value,
            "cumulative_percentage": i.cumulative_percentage,
            "coefficient_of_variation": i.coefficient_of_variation,
        }
        for i in items
    ]


@router.get("/pegging/{material_id}")
def get_pegging_for_material(
    material_id: str,
    run_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(PeggingRecord).filter(
        PeggingRecord.organization_id == org_id, PeggingRecord.material_id == material_id
    )
    if run_id:
        query = query.filter(PeggingRecord.run_id == run_id)
    items = query.order_by(PeggingRecord.bom_level).all()
    return [
        {
            "source_product_id": i.source_product_id,
            "bom_level": i.bom_level,
            "period_id": i.period_id,
            "quantity_required": i.quantity_required,
        }
        for i in items
    ]


@router.get("/purchase-releases")
def list_purchase_releases(
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(PurchaseOrderRelease).filter(PurchaseOrderRelease.organization_id == org_id)
    if status_filter:
        query = query.filter(PurchaseOrderRelease.status == status_filter)
    items = query.order_by(PurchaseOrderRelease.release_date).all()
    return [
        {
            "id": i.id,
            "material_id": i.material_id,
            "release_date": i.release_date,
            "due_date": i.due_date,
            "recommended_quantity": i.recommended_quantity,
            "status": i.status,
        }
        for i in items
    ]


@router.post("/purchase-releases/{release_id}/approve")
def approve_purchase_release(
    release_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    from datetime import datetime, timezone

    release = (
        db.query(PurchaseOrderRelease)
        .filter(PurchaseOrderRelease.id == release_id, PurchaseOrderRelease.organization_id == org_id)
        .first()
    )
    if not release:
        return {"error": "یافت نشد"}
    release.status = "approved"
    release.approved_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "approved"}


@router.get("/reschedule-recommendations")
def list_reschedule_recommendations(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    items = (
        db.query(RescheduleRecommendation)
        .filter(RescheduleRecommendation.organization_id == org_id)
        .order_by(RescheduleRecommendation.created_at.desc())
        .all()
    )
    return [
        {
            "id": i.id,
            "incoming_order_id": i.incoming_order_id,
            "current_due_date": i.current_due_date,
            "recommended_due_date": i.recommended_due_date,
            "action": i.action,
            "days_delta": i.days_delta,
            "reason": i.reason,
            "is_applied": bool(i.is_applied),
        }
        for i in items
    ]


@router.get("/production-capability")
def list_producible_quantities(
    run_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """
    سقف تولید فعلی هر محصول بر اساس موجودی مواد و ماده گلوگاه - حلقه اتصال
    کنترل موجودی به برنامه‌ریزی تولید.
    """
    query = db.query(ProducibleQuantity).filter(ProducibleQuantity.organization_id == org_id)
    if run_id:
        query = query.filter(ProducibleQuantity.run_id == run_id)
    else:
        latest_run = query.order_by(ProducibleQuantity.created_at.desc()).first()
        if latest_run:
            query = query.filter(ProducibleQuantity.run_id == latest_run.run_id)

    items = query.order_by(ProducibleQuantity.producible_quantity).all()
    return [
        {
            "product_id": i.product_id,
            "producible_quantity": i.producible_quantity,
            "bottleneck_material_id": i.bottleneck_material_id,
            "bottleneck_available": i.bottleneck_available,
            "bottleneck_safety_stock": i.bottleneck_safety_stock,
            "bottleneck_consumption_rate": i.bottleneck_consumption_rate,
        }
        for i in items
    ]


@router.get("/production-constraints")
def list_production_constraints(
    run_id: str | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """
    خلاصه محدودیت تولید: از چه دوره‌ای هر محصول به خاطر کدام ماده متوقف می‌شود و
    از چه دوره‌ای دوباره امکان‌پذیر خواهد شد.
    """
    query = db.query(ProductionConstraintSummary).filter(ProductionConstraintSummary.organization_id == org_id)
    if run_id:
        query = query.filter(ProductionConstraintSummary.run_id == run_id)
    else:
        latest = query.order_by(ProductionConstraintSummary.created_at.desc()).first()
        if latest:
            query = query.filter(ProductionConstraintSummary.run_id == latest.run_id)
    if status_filter:
        query = query.filter(ProductionConstraintSummary.status == status_filter)

    items = query.all()
    return [
        {
            "product_id": i.product_id,
            "status": i.status,
            "constrained_from_period_id": i.constrained_from_period_id,
            "blocking_material_id": i.blocking_material_id,
            "resumes_at_period_id": i.resumes_at_period_id,
        }
        for i in items
    ]


# ==================== وضعیت موجودی + اکشن روزانه ====================

@router.get("/inventory-status")
def list_inventory_status(
    run_id: str | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """داشبورد وضعیت موجودی - معادل شیت «وضعیت_موجودی»."""
    from app.models.dashboard import InventoryStatusSnapshot

    query = db.query(InventoryStatusSnapshot).filter(InventoryStatusSnapshot.organization_id == org_id)
    if run_id:
        query = query.filter(InventoryStatusSnapshot.run_id == run_id)
    else:
        latest = query.order_by(InventoryStatusSnapshot.created_at.desc()).first()
        if latest:
            query = query.filter(InventoryStatusSnapshot.run_id == latest.run_id)
    if status_filter:
        query = query.filter(InventoryStatusSnapshot.status == status_filter)

    items = query.all()
    return [
        {
            "material_id": i.material_id,
            "current_stock": i.current_stock,
            "safety_stock": i.safety_stock,
            "reorder_point": i.reorder_point,
            "order_up_to_level": i.order_up_to_level,
            "coverage_days": i.coverage_days,
            "inventory_value": i.inventory_value,
            "status": i.status,
            "priority": i.priority,
            "recommended_action": i.recommended_action,
        }
        for i in items
    ]


@router.get("/daily-action")
def list_daily_action(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """اکشن روزانه - معادل شیت «اکشن_روزانه»: فقط ردیف‌هایی که نیاز به اقدام دارند، مرتب بر اساس اولویت."""
    from app.models.dashboard import InventoryStatusSnapshot

    latest = (
        db.query(InventoryStatusSnapshot)
        .filter(InventoryStatusSnapshot.organization_id == org_id)
        .order_by(InventoryStatusSnapshot.created_at.desc())
        .first()
    )
    if not latest:
        return []
    items = (
        db.query(InventoryStatusSnapshot)
        .filter(
            InventoryStatusSnapshot.organization_id == org_id,
            InventoryStatusSnapshot.run_id == latest.run_id,
            InventoryStatusSnapshot.priority.isnot(None),
        )
        .order_by(InventoryStatusSnapshot.priority)
        .all()
    )
    return [
        {
            "material_id": i.material_id,
            "priority": i.priority,
            "status": i.status,
            "current_stock": i.current_stock,
            "reorder_point": i.reorder_point,
            "coverage_days": i.coverage_days,
            "recommended_action": i.recommended_action,
        }
        for i in items
    ]


# ==================== سیگنال تقاضای واقعی + موجودی کالای ساخته‌شده ====================

@router.get("/demand-signals")
def list_demand_signals(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    """نرخ فروش واقعی اخیر - معادل شیت «میانگین ۷ روز»."""
    from app.models.dashboard import DemandSignal

    items = db.query(DemandSignal).filter(DemandSignal.organization_id == org_id).all()
    return [{"product_id": i.product_id, "avg_daily_rate": i.avg_daily_rate, "window_days": i.window_days} for i in items]


@router.get("/finished-goods-inventory")
def list_finished_goods_inventory(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    """موجودی کالای ساخته‌شده - معادل شیت «موجودی»."""
    from app.models.dashboard import FinishedGoodsInventory

    items = db.query(FinishedGoodsInventory).filter(FinishedGoodsInventory.organization_id == org_id).all()
    return [{"product_id": i.product_id, "on_hand_quantity": i.on_hand_quantity} for i in items]


# ==================== انحراف مصرف برنامه‌ای (شامل ورود دستی مصرف واقعی) ====================

@router.post("/actual-consumption")
def record_actual_consumption(
    material_id: str,
    period_id: str,
    actual_quantity: float,
    note: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """
    ثبت مصرف واقعی ماده در یک دوره - معادل ورودی دستی کارشناس در شیت
    «انحراف_مصرف_برنامه‌ای». این تنها فیلد در کل موتور MRP است که همیشه دستی وارد می‌شود.
    """
    from app.models.dashboard import ActualConsumption

    existing = (
        db.query(ActualConsumption)
        .filter(
            ActualConsumption.organization_id == org_id,
            ActualConsumption.material_id == material_id,
            ActualConsumption.period_id == period_id,
        )
        .first()
    )
    if existing:
        existing.actual_quantity = actual_quantity
        existing.note = note
    else:
        db.add(
            ActualConsumption(
                organization_id=org_id,
                material_id=material_id,
                period_id=period_id,
                actual_quantity=actual_quantity,
                note=note,
            )
        )
    db.commit()
    return {"status": "saved"}


@router.get("/consumption-deviation/{period_id}")
def get_consumption_deviation(
    period_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """گزارش انحراف مصرف برنامه‌ای در برابر مصرف واقعی ثبت‌شده - معادل شیت «انحراف_مصرف_برنامه‌ای»."""
    from app.services.consumption_deviation import get_consumption_deviation_report

    return get_consumption_deviation_report(db, org_id, period_id)


# ==================== برنامه تولید روزانه + پوشش روزانه بحرانی ====================

@router.get("/daily-periods")
def list_daily_periods(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.daily import DailyPeriod

    items = (
        db.query(DailyPeriod)
        .filter(DailyPeriod.organization_id == org_id)
        .order_by(DailyPeriod.sequence)
        .all()
    )
    return [{"id": p.id, "date": p.date, "sequence": p.sequence} for p in items]


@router.get("/daily-production-plan/{product_id}")
def get_daily_production_plan(
    product_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """برنامه تولید روزانه یک محصول در افق ۳۲ روزه - معادل شیت «تحلیل_تولید_روزانه»."""
    from app.models.daily import DailyProductionPlan, DailyPeriod

    items = (
        db.query(DailyProductionPlan)
        .join(DailyPeriod, DailyProductionPlan.daily_period_id == DailyPeriod.id)
        .filter(DailyProductionPlan.organization_id == org_id, DailyProductionPlan.product_id == product_id)
        .order_by(DailyPeriod.sequence)
        .all()
    )
    return [
        {
            "daily_period_id": i.daily_period_id,
            "planned_demand": i.planned_demand,
            "planned_production": i.planned_production,
            "export_production": i.export_production,
            "end_of_day_inventory": i.end_of_day_inventory,
            "is_manual_override": bool(i.is_manual_override),
        }
        for i in items
    ]


@router.post("/daily-production-plan/{product_id}/{daily_period_id}")
def set_daily_production(
    product_id: str,
    daily_period_id: str,
    production_qty: float,
    export_qty: float = 0,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """ثبت مقدار تولید روزانه‌ی دستی (سلول‌های آبی شیت اصلی «تحلیل_تولید_روزانه»)."""
    from app.services.daily_production import set_manual_daily_production

    record = set_manual_daily_production(db, org_id, product_id, daily_period_id, production_qty, export_qty)
    return {"status": "saved", "end_of_day_inventory": record.end_of_day_inventory}


@router.get("/critical-daily-coverage")
def list_critical_daily_coverage(
    material_id: str | None = None,
    run_id: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """پوشش روزانه کالاهای بحرانی - معادل شیت «پوشش_روزانه_بحرانی»."""
    from app.models.daily import DailyCriticalCoverage, DailyPeriod

    query = db.query(DailyCriticalCoverage).filter(DailyCriticalCoverage.organization_id == org_id)
    if run_id:
        query = query.filter(DailyCriticalCoverage.run_id == run_id)
    else:
        latest = query.order_by(DailyCriticalCoverage.created_at.desc()).first()
        if latest:
            query = query.filter(DailyCriticalCoverage.run_id == latest.run_id)
    if material_id:
        query = query.filter(DailyCriticalCoverage.material_id == material_id)

    items = (
        query.join(DailyPeriod, DailyCriticalCoverage.daily_period_id == DailyPeriod.id)
        .order_by(DailyPeriod.sequence)
        .all()
    )
    return [
        {
            "material_id": i.material_id,
            "daily_period_id": i.daily_period_id,
            "projected_end_of_day_stock": i.projected_end_of_day_stock,
            "daily_consumption": i.daily_consumption,
            "is_below_safety_stock": bool(i.is_below_safety_stock),
            "is_stockout": bool(i.is_stockout),
        }
        for i in items
    ]


@router.get("/critical-daily-coverage/summary")
def critical_daily_coverage_summary(
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """
    خلاصه‌ی یک‌ردیفه به ازای هر ماده بحرانی: اولین روزی که زیر SS می‌افتد و اولین روز
    اتمام موجودی - دقیقاً ستون‌های کلیدی «روز افت زیر SS» و «روز اتمام موجودی» شیت اصلی.
    """
    from app.models.daily import DailyCriticalCoverage, DailyPeriod

    latest = (
        db.query(DailyCriticalCoverage)
        .filter(DailyCriticalCoverage.organization_id == org_id)
        .order_by(DailyCriticalCoverage.created_at.desc())
        .first()
    )
    if not latest:
        return []

    rows = (
        db.query(DailyCriticalCoverage, DailyPeriod)
        .join(DailyPeriod, DailyCriticalCoverage.daily_period_id == DailyPeriod.id)
        .filter(DailyCriticalCoverage.organization_id == org_id, DailyCriticalCoverage.run_id == latest.run_id)
        .order_by(DailyPeriod.sequence)
        .all()
    )

    summary: dict[str, dict] = {}
    for cov, period in rows:
        entry = summary.setdefault(
            cov.material_id, {"material_id": cov.material_id, "day_below_ss": None, "day_stockout": None}
        )
        if cov.is_below_safety_stock and entry["day_below_ss"] is None:
            entry["day_below_ss"] = period.sequence
        if cov.is_stockout and entry["day_stockout"] is None:
            entry["day_stockout"] = period.sequence

    return list(summary.values())


# ==================== ماتریس کامل برنامه تولید روزانه (مطابق شیت «تحلیل_تولید_روزانه») ====================

@router.get("/daily-production-matrix")
def get_daily_production_matrix(
    production_line: str | None = None,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """
    ماتریس کامل برنامه تولید روزانه‌ی همه‌ی محصولات - دقیقاً معادل ساختار شیت
    «تحلیل_تولید_روزانه»: هر محصول ۴ ردیف (تقاضا/تولید/صادراتی/موجودی پایان روز)
    و ستون‌ها روزهای ۱ تا ۳۲، گروه‌بندی‌شده بر اساس خط تولید.
    """
    from app.models.materials import Product
    from app.models.daily import DailyProductionPlan, DailyPeriod

    periods = (
        db.query(DailyPeriod)
        .filter(DailyPeriod.organization_id == org_id)
        .order_by(DailyPeriod.sequence)
        .all()
    )
    period_ids_ordered = [p.id for p in periods]

    products_query = db.query(Product).filter(Product.organization_id == org_id)
    if production_line:
        products_query = products_query.filter(Product.production_line == production_line)
    products = products_query.order_by(Product.production_line, Product.code).all()

    plans = (
        db.query(DailyProductionPlan)
        .filter(DailyProductionPlan.organization_id == org_id)
        .all()
    )
    plans_by_product: dict[str, dict[str, DailyProductionPlan]] = {}
    for pl in plans:
        plans_by_product.setdefault(pl.product_id, {})[pl.daily_period_id] = pl

    matrix = []
    for product in products:
        product_plans = plans_by_product.get(product.id, {})
        if not product_plans:
            continue  # این محصول در ماه جاری MPS ندارد

        days = []
        for pid in period_ids_ordered:
            row = product_plans.get(pid)
            days.append(
                {
                    "daily_period_id": pid,
                    "demand": row.planned_demand if row else 0,
                    "production": (row.planned_production if row and row.planned_production is not None else (row.planned_demand if row else 0)),
                    "export": row.export_production if row else 0,
                    "end_inventory": row.end_of_day_inventory if row else 0,
                    "is_manual": bool(row.is_manual_override) if row else False,
                }
            )

        matrix.append(
            {
                "product_id": product.id,
                "product_code": product.code,
                "product_name": product.name,
                "production_line": product.production_line or "بدون خط تعریف‌شده",
                "days": days,
            }
        )

    return {
        "periods": [{"id": p.id, "sequence": p.sequence, "date": p.date} for p in periods],
        "products": matrix,
    }


@router.get("/production-lines")
def list_production_lines(db: Session = Depends(get_db), org_id: str = Depends(get_current_org_id)):
    from app.models.materials import Product

    lines = (
        db.query(Product.production_line)
        .filter(Product.organization_id == org_id, Product.production_line.isnot(None))
        .distinct()
        .all()
    )
    return sorted({l[0] for l in lines if l[0]})
