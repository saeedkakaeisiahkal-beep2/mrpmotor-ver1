from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id
from app.models.materials import Material, Product, BomLine
from app.models.planning import InventoryIntake
from app.models.mrp import MrpResult

router = APIRouter(prefix="/api/materials", tags=["materials"])


@router.get("")
def list_materials(
    q: str | None = Query(None, description="جستجو بر اساس کد یا نام"),
    abc_class: str | None = None,
    xyz_class: str | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(Material).filter(Material.organization_id == org_id)
    if q:
        like = f"%{q}%"
        query = query.filter((Material.code.ilike(like)) | (Material.name.ilike(like)))
    if abc_class:
        query = query.filter(Material.abc_class == abc_class.upper())
    if xyz_class:
        query = query.filter(Material.xyz_class == xyz_class.upper())

    total = query.count()
    items = query.order_by(Material.code).offset(skip).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "id": m.id,
                "code": m.code,
                "name": m.name,
                "unit": m.unit,
                "lead_time_days": m.lead_time_days,
                "safety_stock": m.safety_stock,
                "abc_class": m.abc_class,
                "xyz_class": m.xyz_class,
                "is_purchased": m.is_purchased,
                "is_manufactured": m.is_manufactured,
            }
            for m in items
        ],
    }


@router.get("/{material_id}")
def get_material_detail(
    material_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    """
    جزئیات یک ماده به همراه داده لازم برای ویجت «ضربان پوشش» (نوار رنگی ۳۶ ماهه):
    برای هر دوره‌ی برنامه‌ریزی، آخرین وضعیت موجودی قابل‌دسترس/کمبود از آخرین اجرای MRP.
    """
    material = (
        db.query(Material)
        .filter(Material.id == material_id, Material.organization_id == org_id)
        .first()
    )
    if not material:
        raise HTTPException(status_code=404, detail="ماده یافت نشد")

    coverage_rows = (
        db.query(MrpResult)
        .filter(MrpResult.material_id == material_id, MrpResult.organization_id == org_id)
        .order_by(MrpResult.period_id)
        .all()
    )

    on_hand = (
        db.query(InventoryIntake)
        .filter(InventoryIntake.material_id == material_id, InventoryIntake.organization_id == org_id)
        .all()
    )
    total_on_hand = sum(i.on_hand_quantity for i in on_hand)

    return {
        "id": material.id,
        "code": material.code,
        "name": material.name,
        "unit": material.unit,
        "lead_time_days": material.lead_time_days,
        "safety_stock": material.safety_stock,
        "abc_class": material.abc_class,
        "xyz_class": material.xyz_class,
        "current_on_hand": total_on_hand,
        "coverage_pulse": [
            {
                "period_id": r.period_id,
                "projected_on_hand": r.projected_on_hand,
                "net_requirement": r.net_requirement,
                "status": r.coverage_status,
            }
            for r in coverage_rows
        ],
    }


@router.get("/products/list")
def list_products(
    q: str | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    query = db.query(Product).filter(Product.organization_id == org_id)
    if q:
        like = f"%{q}%"
        query = query.filter((Product.code.ilike(like)) | (Product.name.ilike(like)))
    total = query.count()
    items = query.order_by(Product.code).offset(skip).limit(limit).all()
    return {
        "total": total,
        "items": [{"id": p.id, "code": p.code, "name": p.name, "unit": p.unit} for p in items],
    }


@router.get("/{product_id}/bom")
def get_bom_tree(
    product_id: str,
    db: Session = Depends(get_db),
    org_id: str = Depends(get_current_org_id),
):
    lines = (
        db.query(BomLine)
        .filter(BomLine.parent_product_id == product_id, BomLine.organization_id == org_id)
        .all()
    )
    return [
        {
            "id": ln.id,
            "material_id": ln.material_id,
            "child_product_id": ln.child_product_id,
            "quantity_per": ln.quantity_per,
            "scrap_rate": ln.scrap_rate,
        }
        for ln in lines
    ]
