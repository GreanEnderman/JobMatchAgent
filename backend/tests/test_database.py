from app.core.database import normalize_database_url


def test_normalize_database_url_prefers_psycopg_driver_for_plain_postgresql_scheme() -> None:
    assert (
        normalize_database_url("postgresql://postgres:postgres@localhost:5432/jobmatch")
        == "postgresql+psycopg://postgres:postgres@localhost:5432/jobmatch"
    )


def test_normalize_database_url_keeps_explicit_driver() -> None:
    assert (
        normalize_database_url("postgresql+psycopg://postgres:postgres@localhost:5432/jobmatch")
        == "postgresql+psycopg://postgres:postgres@localhost:5432/jobmatch"
    )
