import os
import ssl
from collections.abc import Generator, Mapping
from pathlib import Path

from dotenv import dotenv_values
from app.database.cloudant import CloudantSession, CloudantStore
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.pool import StaticPool

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEFAULT_DB_PATH = _BACKEND_DIR / "learnmate.db"


def resolve_database_url(config: Mapping[str, str | None]) -> URL:
    """Use IBM Cloud PostgreSQL when configured; SQLite is local development only."""
    production = (config.get("APP_ENV") or "development").strip().lower() == "production"
    raw = (config.get("DATABASE_URL") or "").strip()
    if not raw:
        if production:
            raise RuntimeError("Production requires the IBM Cloud PostgreSQL DATABASE_URL.")
        return URL.create("sqlite", database=_DEFAULT_DB_PATH.as_posix())
    try:
        url = make_url(raw)
    except ArgumentError:
        raise RuntimeError("DATABASE_URL is invalid. Check the database configuration.") from None
    if url.drivername == "sqlite":
        if production:
            raise RuntimeError("SQLite is not permitted in production. Configure IBM Cloud PostgreSQL.")
        return url
    if url.drivername not in {"postgres", "postgresql", "postgresql+pg8000"}:
        raise RuntimeError("DATABASE_URL must point to PostgreSQL (or local SQLite in development).")
    if not url.host or not url.username or not url.password or not url.database:
        raise RuntimeError("PostgreSQL connection configuration is incomplete.")
    query = dict(url.query)
    if query.get("sslmode", "verify-full") != "verify-full":
        raise RuntimeError("PostgreSQL requires sslmode=verify-full to verify the server identity.")
    query["sslmode"] = "verify-full"
    ca_cert = (config.get("DATABASE_SSL_ROOT_CERT") or "").strip()
    if ca_cert:
        query["sslrootcert"] = ca_cert
    # IBM Cloud provides its deployment CA in the connection details.
    if not query.get("sslrootcert"):
        raise RuntimeError("Configure DATABASE_SSL_ROOT_CERT or sslrootcert in DATABASE_URL.")
    return url.set(drivername="postgresql+pg8000", query=query)


_config = {**dotenv_values(_BACKEND_DIR / ".env", interpolate=False), **os.environ}
DATABASE_PROVIDER = (_config.get("DATABASE_PROVIDER") or "sql").strip().lower()
if DATABASE_PROVIDER not in {"sql", "cloudant"}:
    raise RuntimeError("DATABASE_PROVIDER must be sql or cloudant.")
DATABASE_URL = None if DATABASE_PROVIDER == "cloudant" else resolve_database_url(_config)
cloudant_store = None
if DATABASE_PROVIDER == "cloudant":
    cloudant_store = CloudantStore(_config.get("CLOUDANT_URL") or "", _config.get("CLOUDANT_API_KEY") or "", _config.get("CLOUDANT_DATABASE") or "learnmate")


def build_database_engine(url: URL):
    if url.drivername == "sqlite":
        options = {"poolclass": StaticPool} if url.database in (None, ":memory:") else {}
        return create_engine(url, connect_args={"check_same_thread": False}, hide_parameters=True, **options)
    try:
        tls_context = ssl.create_default_context(cafile=url.query["sslrootcert"])
    except (OSError, ssl.SSLError):
        raise RuntimeError("IBM Cloud database CA certificate could not be loaded.") from None
    tls_context.check_hostname = True
    tls_context.verify_mode = ssl.CERT_REQUIRED
    tls_context.minimum_version = ssl.TLSVersion.TLSv1_2
    return create_engine(
        url.difference_update_query(["sslmode", "sslrootcert"]),
        connect_args={"ssl_context": tls_context, "timeout": 10},
        pool_pre_ping=True,
        pool_recycle=300,
        hide_parameters=True,
    )


engine = build_database_engine(DATABASE_URL) if DATABASE_URL is not None else None
if cloudant_store is not None:
    def SessionLocal():
        return CloudantSession(cloudant_store)
else:
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(seed: bool = True) -> None:
    """Initialize the configured database; never add demo users to cloud databases."""
    from app.models import db_models  # noqa: F401

    if cloudant_store is not None:
        cloudant_store.health()
    else:
        Base.metadata.create_all(bind=engine)
    if seed:
        from app.database.seed import seed_database
        with SessionLocal() as db:
            seed_database(db, include_demo=engine is not None and engine.dialect.name == "sqlite")
