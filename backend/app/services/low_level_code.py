"""
محاسبه Low-Level Code - بخش ۲.۵ پرامت Enterprise.

هر ماده/نیمه‌ساخته باید یک Low-Level Code بگیرد: پایین‌ترین سطحی که در کل درخت BOM
(روی همه محصولات) در آن ظاهر می‌شود. این تضمین می‌کند در BOM Explosion، هر Component
دقیقاً یک‌بار و در سطح صحیح خودش پردازش شود (نه چندبار در سطوح مختلف).

الگوریتم استاندارد MRP: از پایین‌ترین سطح شروع کن (Breadth-First روی گراف BOM از بالا
به پایین)، برای هر گره، سطح آن را با بیشینه‌ی (سطح فعلی، عمق مسیر) به‌روزرسانی کن.
"""

from collections import defaultdict, deque
from sqlalchemy.orm import Session

from app.models.materials import Material, Product, BomLine


def compute_low_level_codes(db: Session, org_id: str) -> dict[str, int]:
    bom_lines = db.query(BomLine).filter(BomLine.organization_id == org_id).all()
    children_of: dict[str, list[str]] = defaultdict(list)  # parent_product_id -> [material_id/child_product_id]
    all_child_ids = set()

    for line in bom_lines:
        child_id = line.material_id or line.child_product_id
        if child_id:
            children_of[line.parent_product_id].append(child_id)
            all_child_ids.add(child_id)

    parent_product_ids = set(children_of.keys())
    top_level_products = parent_product_ids - all_child_ids  # محصولاتی که خودشان جزء BOM چیز دیگری نیستند

    level: dict[str, int] = defaultdict(int)
    queue = deque((pid, 0) for pid in top_level_products)
    visited_edges = set()

    while queue:
        node_id, depth = queue.popleft()
        for child_id in children_of.get(node_id, []):
            edge = (node_id, child_id, depth)
            if edge in visited_edges:
                continue
            visited_edges.add(edge)
            new_level = depth + 1
            if new_level > level[child_id]:
                level[child_id] = new_level
            queue.append((child_id, new_level))

    materials_by_id = {m.id: m for m in db.query(Material).filter(Material.organization_id == org_id).all()}
    for material_id, lvl in level.items():
        material = materials_by_id.get(material_id)
        if material:
            material.low_level_code = lvl

    db.commit()
    return dict(level)
