"""
ماژول ارتباط کنترل موجودی ↔ برنامه‌ریزی تولید - معادل شیت‌های «میزان_قابل‌تولید» و
«خلاصه_محدودیت_تولید». این دقیقاً همان چیزی است که فایل اکسل اصلی را از یک موتور MRP
ساده به یک «سیستم جامع برنامه‌ریزی و کنترل موجودی» تبدیل می‌کند: به‌جای فقط گفتن
«چه چیزی سفارش بده»، به تولید می‌گوید «همین الان چقدر می‌توانی تولید کنی و چه زمانی
به خاطر کدام ماده متوقف خواهی شد».

۱. Producible Quantity (سقف تولید فعلی): برای هر محصول، کل خطوط BOM آن پیمایش می‌شود؛
   برای هر ماده: (موجودی خالص - موجودی ایمنی) ÷ نرخ مصرف = سقف تولید بر اساس آن ماده.
   کمینه این مقدار در بین همه مواد BOM = «ماده گلوگاه» و سقف واقعی تولید محصول.

۲. Production Constraint Summary (خلاصه محدودیت تولید): بر اساس نتایج MRP هر دوره،
   اولین دوره‌ای که برای یکی از مواد BOM یک محصول کمبود (shortage) پیش‌بینی می‌شود را
   پیدا می‌کند و آن را به عنوان دوره‌ی توقف تولید و ماده‌ی مقصر گزارش می‌دهد، به همراه
   اولین دوره‌ی بعدی که دوباره پوشش کافی برقرار می‌شود (resume).
"""

import math
from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Product, BomLine, Material
from app.models.planning import PlanningHorizon, InventoryIntake
from app.models.mrp import MrpRun, MrpResult
from app.models.production import ProducibleQuantity, ProductionConstraintSummary


def generate_producible_quantities(db: Session, org_id: str, run: MrpRun) -> list[ProducibleQuantity]:
    products = db.query(Product).filter(Product.organization_id == org_id).all()
    bom_by_parent: dict[str, list[BomLine]] = defaultdict(list)
    for line in db.query(BomLine).filter(BomLine.organization_id == org_id).all():
        bom_by_parent[line.parent_product_id].append(line)

    # موجودی خالص فعلی واقعی هر ماده - مستقیماً از رکوردهای ورود موجودی (نه از نتایج
    # MRP، چون آن مقادیر شامل سفارشات آینده‌ی پیشنهادی هستند نه موجودی فیزیکی الان)
    current_stock: dict[str, float] = defaultdict(float)
    for intake in db.query(InventoryIntake).filter(InventoryIntake.organization_id == org_id):
        if intake.material_id:
            current_stock[intake.material_id] += intake.on_hand_quantity

    materials_by_id = {m.id: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}

    output = []
    for product in products:
        lines = bom_by_parent.get(product.id, [])
        if not lines:
            continue

        best_ceiling = None
        bottleneck_line = None

        for line in lines:
            if not line.material_id or not line.quantity_per:
                continue
            material = materials_by_id.get(line.material_id)
            if not material:
                continue

            available = current_stock.get(line.material_id, 0.0)
            ss = material.safety_stock or 0.0
            usable = max(0.0, available - ss)
            ceiling = usable / line.quantity_per if line.quantity_per > 0 else math.inf

            if best_ceiling is None or ceiling < best_ceiling:
                best_ceiling = ceiling
                bottleneck_line = (line, material, available, ss)

        if best_ceiling is None:
            continue

        line, material, available, ss = bottleneck_line
        record = ProducibleQuantity(
            organization_id=org_id,
            run_id=run.id,
            product_id=product.id,
            producible_quantity=round(best_ceiling, 2),
            bottleneck_material_id=material.id,
            bottleneck_available=round(available, 2),
            bottleneck_safety_stock=round(ss, 2),
            bottleneck_consumption_rate=line.quantity_per,
        )
        db.add(record)
        output.append(record)

    db.commit()
    return output


def generate_production_constraint_summary(db: Session, org_id: str, run: MrpRun) -> list[ProductionConstraintSummary]:
    """
    برای هر محصول، اولین دوره‌ای که یکی از مواد BOM آن به وضعیت «کمبود» می‌رسد را پیدا
    می‌کند (= تولید از آن دوره به بعد به خاطر آن ماده متوقف می‌شود) و اولین دوره‌ی بعدی
    که آن ماده دوباره به وضعیت «ok» برمی‌گردد را به عنوان دوره‌ی از سرگیری گزارش می‌دهد.
    """
    products = db.query(Product).filter(Product.organization_id == org_id).all()
    periods = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .all()
    )
    bom_by_parent: dict[str, list[BomLine]] = defaultdict(list)
    for line in db.query(BomLine).filter(BomLine.organization_id == org_id).all():
        bom_by_parent[line.parent_product_id].append(line)

    results_by_material_period: dict[tuple, MrpResult] = {
        (r.material_id, r.period_id): r
        for r in db.query(MrpResult).filter(MrpResult.run_id == run.id, MrpResult.organization_id == org_id).all()
    }

    output = []
    for product in products:
        material_ids = [ln.material_id for ln in bom_by_parent.get(product.id, []) if ln.material_id]
        if not material_ids:
            continue

        constrained_from = None
        blocking_material_id = None
        resumes_at = None

        for period in periods:
            shortage_material = next(
                (
                    mid
                    for mid in material_ids
                    if results_by_material_period.get((mid, period.id))
                    and results_by_material_period[(mid, period.id)].coverage_status == "shortage"
                ),
                None,
            )
            if shortage_material and constrained_from is None:
                constrained_from = period.id
                blocking_material_id = shortage_material
                continue

            if constrained_from is not None and resumes_at is None:
                still_short = results_by_material_period.get((blocking_material_id, period.id))
                if still_short and still_short.coverage_status != "shortage":
                    resumes_at = period.id
                    break

        status = "constrained" if constrained_from else "ok"
        record = ProductionConstraintSummary(
            organization_id=org_id,
            run_id=run.id,
            product_id=product.id,
            status=status,
            constrained_from_period_id=constrained_from,
            blocking_material_id=blocking_material_id,
            resumes_at_period_id=resumes_at,
        )
        db.add(record)
        output.append(record)

    db.commit()
    return output
