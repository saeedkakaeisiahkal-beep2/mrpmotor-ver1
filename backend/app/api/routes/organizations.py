from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenancy import get_current_org_id, get_current_user
from app.models.organization import Organization, User

router = APIRouter(prefix="/api/organization", tags=["organization"])


@router.get("/me")
def get_my_organization(
    org_id: str = Depends(get_current_org_id),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "status": org.status,
    }
