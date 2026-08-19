"""
توازن انبارها (Warehouse Balancing) - تکمیل بخش ۳.۱ (Multi-Warehouse).

تصمیم معماری: موتور اصلی MRP در سطح سازمان (Central Netting) نت می‌کند - این تنها
روش صحیح برای جلوگیری از Double-Counting وقتی چند انباری هستند که همه به یک منبع
تقاضا (MPS/BOM) خدمت می‌کنند. اگر MRP جداگانه در هر انبار نت شود، نیاز واقعی (که در
سطح سازمان واحد است) چندبار حساب می‌شود.

به‌جای آن، این سرویس یک لایه‌ی مکمل است: بعد از اینکه معلوم شد در سطح سازمان کمبودی
نیست، بررسی می‌کند که آیا موجودی به‌طور نامتوازن بین انبارها پخش شده (یک انبار کمبود
دارد در حالی که انبار دیگر مازاد دارد) و انتقال داخلی (Warehouse Transfer) پیشنهاد
می‌دهد - این دقیقاً الگوی SAP APO / Oracle Fusion برای Multi-Warehouse MRP است.
"""

from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.materials import Material
from app.models.planning import InventoryIntake
from app.models.facilities import Warehouse, WarehouseTransfer


def analyze_warehouse_balance(db: Session, org_id: str) -> list[dict]:
    warehouses = db.query(Warehouse).filter(Warehouse.organization_id == org_id).all()
    if len(warehouses) < 2:
        return []  # توازن فقط وقتی معنا دارد که بیش از یک انبار وجود داشته باشد

    materials = db.query(Material).filter(Material.organization_id == org_id).all()

    stock_by_material_warehouse: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for intake in db.query(InventoryIntake).filter(
        InventoryIntake.organization_id == org_id, InventoryIntake.warehouse_id.isnot(None)
    ):
        if intake.material_id:
            stock_by_material_warehouse[intake.material_id][intake.warehouse_id] += intake.on_hand_quantity

    suggestions = []
    for material in materials:
        per_wh = stock_by_material_warehouse.get(material.id, {})
        if not per_wh:
            continue

        total = sum(per_wh.values())
        if total <= 0:
            continue
        target_per_wh = total / len(warehouses)  # ساده‌سازی: توزیع مساوی هدف (قابل تنظیم به تقاضای هر سایت در آینده)

        shortages = [(wh_id, target_per_wh - qty) for wh_id, qty in per_wh.items() if qty < target_per_wh * 0.5]
        surpluses = [(wh_id, qty - target_per_wh) for wh_id, qty in per_wh.items() if qty > target_per_wh * 1.5]

        for short_wh, short_amount in shortages:
            for surplus_wh, surplus_amount in surpluses:
                if surplus_amount <= 0:
                    continue
                transfer_qty = round(min(short_amount, surplus_amount), 2)
                if transfer_qty <= 0:
                    continue
                suggestions.append(
                    {
                        "material_id": material.id,
                        "material_code": material.code,
                        "from_warehouse_id": surplus_wh,
                        "to_warehouse_id": short_wh,
                        "suggested_quantity": transfer_qty,
                    }
                )

    return suggestions


def create_warehouse_transfer(db: Session, org_id: str, material_id: str, from_wh: str, to_wh: str, quantity: float) -> WarehouseTransfer:
    t = WarehouseTransfer(
        organization_id=org_id, material_id=material_id,
        from_warehouse_id=from_wh, to_warehouse_id=to_wh, quantity=quantity,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t
