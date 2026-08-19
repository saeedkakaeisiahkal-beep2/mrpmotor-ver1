from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, engine
from app import models  # noqa: F401  -- ثبت همه مدل‌ها روی Base قبل از create_all

from app.api.routes import auth as auth_routes
from app.api.routes import materials as materials_routes
from app.api.routes import mrp as mrp_routes
from app.api.routes import advanced as advanced_routes
from app.api.routes import imports as imports_routes
from app.api.routes import organizations as organizations_routes
from app.api.routes import execution as execution_routes
from app.api.routes import enterprise as enterprise_routes

app = FastAPI(title=settings.APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME}


app.include_router(auth_routes.router)
app.include_router(organizations_routes.router)
app.include_router(materials_routes.router)
app.include_router(mrp_routes.router)
app.include_router(advanced_routes.router)
app.include_router(imports_routes.router)
app.include_router(execution_routes.router)
app.include_router(enterprise_routes.router)
