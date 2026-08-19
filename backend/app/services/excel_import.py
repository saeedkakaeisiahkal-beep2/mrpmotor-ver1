"""
سرویس Import فایل اکسل - مبتنی بر Mapping، برای پشتیبانی Multi-tenant.

هر سازمان می‌تواند نگاشت ستون‌های خودش را بدهد (یا از DEFAULT_MAPPING زرکام استفاده کند).
تمام رکوردهای ساخته‌شده با organization_id سازمان جاری برچسب می‌خورند.
"""

from datetime import date, timedelta
import openpyxl
from sqlalchemy.orm import Session

from app.models.materials import Material, Product, BomLine
from app.models.planning import MpsEntry, InventoryIntake, IncomingOrder, PlanningHorizon, Parameter
from app.models.production import ServiceLevelClassMap
from app.models.dashboard import DemandSignal, FinishedGoodsInventory
from app.services.import_mapping import DEFAULT_MAPPING
from app.services.low_level_code import compute_low_level_codes


def _header_index_map(ws, header_row: int) -> dict[str, int]:
    """برمی‌گرداند: {نام ستون: شماره ستون (0-based)}"""
    headers = {}
    for row in ws.iter_rows(min_row=header_row, max_row=header_row, values_only=True):
        for idx, val in enumerate(row):
            if val:
                headers[str(val).strip()] = idx
        break
    return headers


def ensure_planning_horizons(db: Session, org_id: str, start_year: int, start_month_label: str, month_count: int = 36) -> list[PlanningHorizon]:
    """ساخت افق برنامه‌ریزی ۳۶ ماهه اگر از قبل وجود ندارد."""
    existing = (
        db.query(PlanningHorizon)
        .filter(PlanningHorizon.organization_id == org_id)
        .order_by(PlanningHorizon.sequence)
        .all()
    )
    if existing:
        return existing

    horizons = []
    cursor = date.today().replace(day=1)
    for i in range(1, month_count + 1):
        period_end = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        h = PlanningHorizon(
            organization_id=org_id,
            period_label=f"{cursor.year}-{cursor.month:02d}",
            period_start=cursor,
            period_end=period_end,
            sequence=i,
        )
        db.add(h)
        horizons.append(h)
        cursor = (period_end + timedelta(days=1))
    db.commit()
    return horizons


def import_parameters(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> list[PlanningHorizon]:
    """
    Import شیت «پارامترها»: پارامترهای کلی + نقشه سطح سرویس بر اساس کلاس ABC/XYZ (که
    Z-Score واقعی هر ماده را جایگزین یک مقدار ثابت سازمانی می‌کند) + آستانه‌های طبقه‌بندی
    + برچسب واقعی ۳۶ ماه افق (شمسی)، و افق برنامه‌ریزی را با این برچسب‌های واقعی می‌سازد.
    باید پیش از import_materials فراخوانی شود تا افق برنامه‌ریزی با برچسب درست ساخته شود.
    """
    from statistics import NormalDist

    cfg = mapping.get("parameters_sheet")
    if not cfg or cfg["sheet_name"] not in wb.sheetnames:
        return ensure_planning_horizons(db, org_id, 0, "", mapping["mps_sheet"]["month_count"])

    ws = wb[cfg["sheet_name"]]
    rows = list(ws.iter_rows(min_row=1, max_row=ws.max_row, values_only=True))

    # --- پارامترهای کلی مالی/زمانی ---
    start, end = cfg["general_params_rows"]
    for r in range(start - 1, end):
        if r >= len(rows):
            break
        name = rows[r][cfg["name_col"]] if cfg["name_col"] < len(rows[r]) else None
        value = rows[r][cfg["value_col"]] if cfg["value_col"] < len(rows[r]) else None
        if name and value is not None:
            _upsert_parameter(db, org_id, key=str(name).strip(), value=str(value))

    # --- نقشه سطح سرویس بر اساس کلاس ABC/XYZ -> تبدیل به Z-Score با تابع نرمال معکوس ---
    class_row = rows[cfg["service_level_class_row"] - 1]
    value_row = rows[cfg["service_level_value_row"] - 1]
    db.query(ServiceLevelClassMap).filter(ServiceLevelClassMap.organization_id == org_id).delete()
    for col in range(cfg["class_start_col"], len(class_row)):
        cls = class_row[col]
        level = value_row[col] if col < len(value_row) else None
        if not cls or level is None:
            continue
        try:
            level_f = float(level)
            z = NormalDist().inv_cdf(level_f) if 0 < level_f < 1 else 1.65
        except (ValueError, TypeError):
            continue
        db.add(
            ServiceLevelClassMap(
                organization_id=org_id,
                combined_class=str(cls).strip(),
                target_service_level=level_f,
                z_score=round(z, 4),
            )
        )

    # --- آستانه‌های طبقه‌بندی ABC/XYZ ---
    def _row_value(row_key):
        row_idx = cfg.get(row_key)
        if not row_idx or row_idx - 1 >= len(rows):
            return None
        return rows[row_idx - 1][cfg["value_col"]] if cfg["value_col"] < len(rows[row_idx - 1]) else None

    for key, row_key in [
        ("abc_threshold_a", "abc_a_threshold_row"),
        ("abc_threshold_b", "abc_b_threshold_row"),
        ("xyz_threshold_x", "xyz_x_threshold_row"),
        ("xyz_threshold_y", "xyz_y_threshold_row"),
    ]:
        val = _row_value(row_key)
        if val is not None:
            _upsert_parameter(db, org_id, key=key, value=str(val))

    db.commit()

    # --- برچسب واقعی ۳۶ ماه افق -> ساخت/به‌روزرسانی PlanningHorizon ---
    month_row = rows[cfg["month_name_row"] - 1]
    horizons = ensure_planning_horizons(db, org_id, 0, "", cfg["month_count"])
    for i, horizon in enumerate(horizons):
        col = cfg["month_start_col"] + i
        if col < len(month_row) and month_row[col]:
            horizon.period_label = str(month_row[col]).strip()
    db.commit()

    return horizons


def _upsert_parameter(db: Session, org_id: str, key: str, value: str) -> None:
    existing = db.query(Parameter).filter(Parameter.organization_id == org_id, Parameter.key == key).first()
    if existing:
        existing.value = value
    else:
        db.add(Parameter(organization_id=org_id, key=key, value=value))


def import_materials(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> dict[str, Material]:
    """
    Import مستر دیتای مواد. خروجی dict برای استفاده مراحل بعدی: {row_number: Material}
    (برای رفع باگ ورود_موجودی از طریق تناظر شماره ردیف استفاده می‌کنیم)
    """
    cfg = mapping["materials_sheet"]
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]

    by_row_number: dict[int, Material] = {}
    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[c["code"]]] if c["code"] in cols else None
        if not code:
            continue
        row_number = row[cols[c["row_number"]]] if c.get("row_number") in cols else None

        material = Material(
            organization_id=org_id,
            code=str(code).strip(),
            name=str(row[cols[c["name"]]] or "").strip() if c["name"] in cols else "",
            unit=str(row[cols[c["unit"]]] or "").strip() if c.get("unit") in cols else None,
            lead_time_days=_to_int(row[cols[c["lead_time_days"]]]) if c.get("lead_time_days") in cols else 0,
            order_quantity_multiple=_to_float(row[cols[c["order_quantity_multiple"]]]) if c.get("order_quantity_multiple") in cols else None,
            unit_cost=_to_float(row[cols[c["unit_cost"]]]) if c.get("unit_cost") in cols else None,
        )
        db.add(material)
        if row_number is not None:
            try:
                by_row_number[int(row_number)] = material
            except (ValueError, TypeError):
                pass

    db.commit()
    return by_row_number


def import_materials_enrichment(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> None:
    """
    تکمیل مستر دیتای مواد با پارامترهای آماری واقعی از شیت غنی‌تر «کالاها_مواد»:
    Z-Score، انحراف معیار مصرف روزانه، موجودی ایمنی (دستی یا محاسبه‌شده)، EOQ.
    بدون این مرحله، safety_stock صفر می‌ماند و موتور MRP کمبودی تشخیص نمی‌دهد.
    """
    cfg = mapping.get("materials_enrichment_sheet")
    if not cfg or cfg["sheet_name"] not in wb.sheetnames:
        return
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]

    materials_by_code = {m.code: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[c["code"]]] if c["code"] in cols else None
        if not code:
            continue
        material = materials_by_code.get(str(code).strip())
        if not material:
            continue

        if c.get("service_level_z") in cols:
            material.service_level_z = _to_float(row[cols[c["service_level_z"]]])
        if c.get("demand_std_dev") in cols:
            material.demand_std_dev = _to_float(row[cols[c["demand_std_dev"]]])
        if c.get("eoq") in cols:
            eoq_val = _to_float(row[cols[c["eoq"]]])
            if eoq_val:
                material.eoq = eoq_val

        # اولویت: مقدار دستی Override، سپس مقدار محاسبه‌شده در اکسل خودش
        ss_override = _to_float(row[cols[c["safety_stock_override"]]]) if c.get("safety_stock_override") in cols else None
        ss_calculated = _to_float(row[cols[c["safety_stock_calculated"]]]) if c.get("safety_stock_calculated") in cols else None
        if ss_override:
            material.safety_stock = ss_override
        elif ss_calculated:
            material.safety_stock = ss_calculated

    db.commit()


def import_bom_and_products(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> None:
    cfg = mapping["bom_sheet"]
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]

    materials_by_code = {m.code: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}
    products_by_code: dict[str, Product] = {}

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        parent_code = row[cols[c["parent_product_code"]]] if c["parent_product_code"] in cols else None
        material_code = row[cols[c["material_code"]]] if c["material_code"] in cols else None
        if not parent_code:
            continue
        parent_code = str(parent_code).strip()

        if parent_code not in products_by_code:
            existing = (
                db.query(Product)
                .filter(Product.organization_id == org_id, Product.code == parent_code)
                .first()
            )
            if not existing:
                existing = Product(
                    organization_id=org_id,
                    code=parent_code,
                    name=str(row[cols[c["parent_product_name"]]] or "").strip() if c.get("parent_product_name") in cols else parent_code,
                    unit=str(row[cols[c["unit"]]] or "").strip() if c.get("unit") in cols else None,
                )
                db.add(existing)
                db.flush()
            products_by_code[parent_code] = existing

        parent = products_by_code[parent_code]
        qty_per = _to_float(row[cols[c["quantity_per"]]]) if c.get("quantity_per") in cols else 1.0

        material = materials_by_code.get(str(material_code).strip()) if material_code else None
        # اگر ماده پیدا نشد و کد در فهرست محصولات (نیمه‌ساخته) بود، به‌عنوان child_product ثبت می‌شود
        child_product = None
        if not material and material_code:
            child_product = products_by_code.get(str(material_code).strip())

        if material or child_product:
            db.add(
                BomLine(
                    organization_id=org_id,
                    parent_product_id=parent.id,
                    material_id=material.id if material else None,
                    child_product_id=child_product.id if child_product else None,
                    quantity_per=qty_per or 1.0,
                )
            )

    db.commit()


def import_mps(db: Session, org_id: str, wb, horizons: list[PlanningHorizon], mapping: dict = DEFAULT_MAPPING) -> None:
    cfg = mapping["mps_sheet"]
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])

    products_by_code = {p.code: p for p in db.query(Product).filter(Product.organization_id == org_id).all()}
    first_month_idx = cfg["first_month_col_index"] - 1  # به 0-based

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[cfg["product_code_col"]]] if cfg["product_code_col"] in cols else None
        if not code:
            continue
        product = products_by_code.get(str(code).strip())
        if not product:
            continue

        for i in range(min(cfg["month_count"], len(horizons))):
            col_idx = first_month_idx + i
            if col_idx >= len(row):
                break
            qty = _to_float(row[col_idx]) or 0
            if qty:
                db.add(
                    MpsEntry(
                        organization_id=org_id,
                        product_id=product.id,
                        period_id=horizons[i].id,
                        planned_quantity=qty,
                    )
                )
    db.commit()


def import_inventory(db: Session, org_id: str, wb, materials_by_row: dict[int, Material], mapping: dict = DEFAULT_MAPPING) -> None:
    """
    Import موجودی اولیه با رفع باگ شناخته‌شده: اگر ستون «کد کالا» در شیت ورود_موجودی
    خالی بود، از تناظر شماره ردیف با شیت مستر_دیتا_مواد استفاده می‌کنیم.
    """
    cfg = mapping["inventory_sheet"]
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]

    materials_by_code = {m.code: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        row_number = row[cols[c["row_number"]]] if c.get("row_number") in cols else None
        code = row[cols[c["code"]]] if c.get("code") in cols and cols[c["code"]] < len(row) else None

        physical = _to_float(row[cols[c["total_physical"]]]) if c.get("total_physical") in cols else 0
        blocked = _to_float(row[cols[c["blocked"]]]) if c.get("blocked") in cols else 0
        qi = _to_float(row[cols[c["quality_inspection"]]]) if c.get("quality_inspection") in cols else 0
        qty = (physical or 0) - (blocked or 0) - (qi or 0)

        material = None
        if code:
            material = materials_by_code.get(str(code).strip())
        if not material and cfg.get("fallback_join_on_row_number") and row_number is not None:
            try:
                material = materials_by_row.get(int(row_number))
            except (ValueError, TypeError):
                material = None

        if not material:
            continue

        db.add(
            InventoryIntake(
                organization_id=org_id,
                material_id=material.id,
                row_number=int(row_number) if row_number is not None else None,
                on_hand_quantity=qty or 0,
            )
        )
    db.commit()


def import_incoming_orders(db: Session, org_id: str, wb, horizons: list[PlanningHorizon], mapping: dict = DEFAULT_MAPPING) -> None:
    cfg = mapping["incoming_orders_sheet"]
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]

    materials_by_code = {m.code: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[c["code"]]] if c.get("code") in cols else None
        if not code:
            continue
        material = materials_by_code.get(str(code).strip())
        if not material:
            continue

        qty = _to_float(row[cols[c["quantity"]]]) if c.get("quantity") in cols else 0
        month_idx = _to_int(row[cols[c["due_month_index"]]]) if c.get("due_month_index") in cols else None

        due_date = None
        if month_idx and 1 <= month_idx <= len(horizons):
            due_date = horizons[month_idx - 1].period_start

        db.add(
            IncomingOrder(
                organization_id=org_id,
                material_id=material.id,
                order_type="purchase",
                quantity=qty or 0,
                due_date=due_date,
                status="open",
            )
        )
    db.commit()


def import_demand_signal(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> None:
    cfg = mapping.get("demand_signal_sheet")
    if not cfg or cfg["sheet_name"] not in wb.sheetnames:
        return
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]
    products_by_code = {p.code: p for p in db.query(Product).filter(Product.organization_id == org_id).all()}

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[c["product_code"]]] if c["product_code"] in cols else None
        if not code:
            continue
        product = products_by_code.get(str(code).strip())
        if not product:
            continue
        rate = _to_float(row[cols[c["avg_daily_rate"]]]) if c["avg_daily_rate"] in cols else None
        if rate is None:
            continue
        db.add(DemandSignal(organization_id=org_id, product_id=product.id, avg_daily_rate=rate, window_days="7"))
    db.commit()


def import_finished_goods_inventory(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> None:
    cfg = mapping.get("finished_goods_sheet")
    if not cfg or cfg["sheet_name"] not in wb.sheetnames:
        return
    ws = wb[cfg["sheet_name"]]
    products_by_code = {p.code: p for p in db.query(Product).filter(Product.organization_id == org_id).all()}

    for row in ws.iter_rows(min_row=cfg["data_start_row"], values_only=True):
        if cfg["product_code_col"] >= len(row):
            continue
        code = row[cfg["product_code_col"]]
        if not code:
            continue
        product = products_by_code.get(str(code).strip())
        if not product:
            continue
        on_hand = _to_float(row[cfg["on_hand_col"]]) if cfg["on_hand_col"] < len(row) else None
        secondary = _to_float(row[cfg["secondary_col"]]) if cfg["secondary_col"] < len(row) else None
        db.add(
            FinishedGoodsInventory(
                organization_id=org_id,
                product_id=product.id,
                on_hand_quantity=on_hand or 0,
                secondary_quantity=secondary,
            )
        )
    db.commit()


def import_mps_semi_finished(db: Session, org_id: str, wb, horizons: list[PlanningHorizon], mapping: dict = DEFAULT_MAPPING) -> None:
    cfg = mapping.get("mps_semi_finished_sheet")
    if not cfg or cfg["sheet_name"] not in wb.sheetnames:
        return
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    products_by_code = {p.code: p for p in db.query(Product).filter(Product.organization_id == org_id).all()}
    first_month_idx = cfg["first_month_col_index"] - 1

    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[cfg["product_code_col"]]] if cfg["product_code_col"] in cols else None
        if not code:
            continue
        product = products_by_code.get(str(code).strip())
        if not product:
            continue
        for i in range(min(cfg["month_count"], len(horizons))):
            col_idx = first_month_idx + i
            if col_idx >= len(row):
                break
            qty = _to_float(row[col_idx]) or 0
            if qty:
                db.add(
                    MpsEntry(
                        organization_id=org_id,
                        product_id=product.id,
                        period_id=horizons[i].id,
                        planned_quantity=qty,
                        is_semi_finished=1,
                    )
                )
    db.commit()


def import_production_lines(db: Session, org_id: str, wb, mapping: dict = DEFAULT_MAPPING) -> None:
    """نگاشت محصول -> خط تولید، معادل شیت «نقشه_برنامه_روزانه» (برای گروه‌بندی برنامه تولید روزانه)."""
    cfg = mapping.get("production_line_map_sheet")
    if not cfg or cfg["sheet_name"] not in wb.sheetnames:
        return
    ws = wb[cfg["sheet_name"]]
    cols = _header_index_map(ws, cfg["header_row"])
    c = cfg["columns"]

    products_by_code = {p.code: p for p in db.query(Product).filter(Product.organization_id == org_id).all()}
    for row in ws.iter_rows(min_row=cfg["header_row"] + 1, values_only=True):
        code = row[cols[c["product_code"]]] if c["product_code"] in cols else None
        if not code:
            continue
        product = products_by_code.get(str(code).strip())
        if not product:
            continue
        line = row[cols[c["production_line"]]] if c.get("production_line") in cols else None
        if line:
            product.production_line = str(line).strip()
    db.commit()


def import_full_excel(db: Session, org_id: str, file_path: str, mapping: dict = DEFAULT_MAPPING) -> dict:
    """نقطه ورود اصلی: کل فایل اکسل یک سازمان را با نگاشت داده‌شده وارد می‌کند."""
    wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)

    horizons = import_parameters(db, org_id, wb, mapping)
    materials_by_row = import_materials(db, org_id, wb, mapping)
    import_materials_enrichment(db, org_id, wb, mapping)
    import_bom_and_products(db, org_id, wb, mapping)
    compute_low_level_codes(db, org_id)
    import_mps(db, org_id, wb, horizons, mapping)
    import_inventory(db, org_id, wb, materials_by_row, mapping)
    import_incoming_orders(db, org_id, wb, horizons, mapping)
    import_mps_semi_finished(db, org_id, wb, horizons, mapping)
    import_production_lines(db, org_id, wb, mapping)
    import_demand_signal(db, org_id, wb, mapping)
    import_finished_goods_inventory(db, org_id, wb, mapping)

    return {
        "materials": db.query(Material).filter(Material.organization_id == org_id).count(),
        "products": db.query(Product).filter(Product.organization_id == org_id).count(),
        "bom_lines": db.query(BomLine).filter(BomLine.organization_id == org_id).count(),
        "mps_entries": db.query(MpsEntry).filter(MpsEntry.organization_id == org_id).count(),
        "service_level_classes": db.query(ServiceLevelClassMap).filter(ServiceLevelClassMap.organization_id == org_id).count(),
    }


def _to_float(val) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _to_int(val) -> int | None:
    f = _to_float(val)
    return int(f) if f is not None else None
