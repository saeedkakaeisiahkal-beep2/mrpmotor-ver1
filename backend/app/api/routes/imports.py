import os
import tempfile
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id, require_role
from app.models.organization import UserRole
from app.services.excel_import import import_full_excel
from app.services.import_mapping import DEFAULT_MAPPING

router = APIRouter(prefix="/api/import", tags=["import"])


@router.post("/excel")
async def import_excel_file(
    file: UploadFile = File(...),
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    _user=Depends(require_role(UserRole.mrp_controller)),
):
    """
    Import فایل اکسل شرکت جاری با نگاشت پیش‌فرض (ساختار زرکام).
    برای شرکت‌های جدید با ساختار متفاوت، مرحله Mapping اختصاصی در نسخه بعدی
    از طریق /api/import/mapping قابل تنظیم و ذخیره در دیتابیس خواهد بود.
    """
    if not file.filename.endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="فقط فایل اکسل (.xlsx) پذیرفته می‌شود")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        summary = import_full_excel(db, org_id, tmp_path, DEFAULT_MAPPING)
    finally:
        os.unlink(tmp_path)

    return {"status": "success", "summary": summary}


@router.get("/mapping/default")
def get_default_mapping():
    """نگاشت پیش‌فرض ستون‌ها - برای نمایش/ویرایش در UI مرحله onboarding شرکت‌های جدید."""
    return DEFAULT_MAPPING
