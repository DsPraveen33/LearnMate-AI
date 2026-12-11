import ssl

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.database.seed import seed_database
from app.database.session import build_database_engine, resolve_database_url
from app.main import health
from app.models.db_models import Course, Skill, Student, StudentProgress, LearningRoadmap


DUMMY_URL = "postgres://learner:example-password@db.example.invalid:5432/learnmate"


def test_cloud_url_uses_pg8000_and_verified_tls(monkeypatch):
    url = resolve_database_url({"APP_ENV": "production", "DATABASE_URL": DUMMY_URL, "DATABASE_SSL_ROOT_CERT": "certificate.pem"})
    assert url.drivername == "postgresql+pg8000"
    assert url.query["sslmode"] == "verify-full"
    assert url.query["sslrootcert"] == "certificate.pem"
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    def mock_tls(cafile):
        assert cafile == "certificate.pem"
        return context
    monkeypatch.setattr(ssl, "create_default_context", mock_tls)
    engine = build_database_engine(url)
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    assert context.minimum_version == ssl.TLSVersion.TLSv1_2
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "pg8000"
    finally:
        engine.dispose()


def test_production_cannot_fall_back_to_sqlite():
    for config in ({"APP_ENV": "production"}, {"APP_ENV": "production", "DATABASE_URL": "sqlite:///:memory:"}):
        with pytest.raises(RuntimeError):
            resolve_database_url(config)
    assert resolve_database_url({}).drivername == "sqlite"


def test_requires_ca_and_verified_transport():
    with pytest.raises(RuntimeError, match="SSL_ROOT_CERT"):
        resolve_database_url({"DATABASE_URL": DUMMY_URL})
    with pytest.raises(RuntimeError, match="verify-full"):
        resolve_database_url({"DATABASE_URL": DUMMY_URL + "?sslmode=disable", "DATABASE_SSL_ROOT_CERT": "certificate.pem"})
    url = resolve_database_url({"DATABASE_URL": DUMMY_URL + "?sslmode=verify-full&sslrootcert=certificate.pem"})
    assert url.query["sslrootcert"] == "certificate.pem"


def test_cloud_seed_only_adds_shared_catalog(db_session):
    seed_database(db_session, include_demo=False)
    assert db_session.scalars(select(Course)).first() is not None
    assert db_session.scalars(select(Skill)).first() is not None
    assert db_session.scalars(select(Student)).first() is None
    assert db_session.scalars(select(StudentProgress)).first() is None
    assert db_session.scalars(select(LearningRoadmap)).first() is None


def test_health_checks_database_and_hides_connection_errors(db_session):
    assert health(db_session) == {"status": "healthy", "database": "connected"}
    class Unavailable:
        def execute(self, statement):
            raise OperationalError("SELECT 1", {}, Exception("private connection info"))
    with pytest.raises(HTTPException) as error:
        health(Unavailable())
    assert error.value.status_code == 503
    assert error.value.detail == "Database is unavailable."
