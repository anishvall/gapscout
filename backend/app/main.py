from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.config import get_settings
from app.database import init_db
from app.logging_config import configure_logging, log
from app.routers import analyses, auth, catalog, consumer, datasets, demand, geo, reports, research
from app.status import FEATURE_STATUS

settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=[f"{settings.rate_limit_per_minute}/minute"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    log.info("startup", environment=settings.environment, sqlite=settings.is_sqlite)
    yield


app = FastAPI(title="GapScout API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(datasets.router)
app.include_router(analyses.router)
app.include_router(demand.router)
app.include_router(consumer.router)
app.include_router(reports.router)
app.include_router(geo.router)
app.include_router(research.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "gapscout",
        "environment": settings.environment,
        "database": "sqlite" if settings.is_sqlite else "postgresql",
        "nlp_provider": "deterministic-lexicon-v1",
        "feature_status": FEATURE_STATUS,
        "public_deployment": "not_authorized",
    }


@app.middleware("http")
async def log_requests(request: Request, call_next):
    response = await call_next(request)
    log.info("request", method=request.method, path=request.url.path, status=response.status_code)
    return response
