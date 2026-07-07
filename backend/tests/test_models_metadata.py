from sqlalchemy import ForeignKeyConstraint

from app.models import Base


CORE_TABLES = {
    "users",
    "schools",
    "student_accounts",
    "jobs",
    "job_source_mappings",
    "student_preferences",
    "student_profiles",
    "resume_submissions",
    "recommendations",
    "recommendation_run_logs",
    "job_feedback",
    "task_runs",
}


def test_core_tables_are_registered() -> None:
    assert CORE_TABLES.issubset(Base.metadata.tables.keys())


def test_core_tables_have_standard_columns() -> None:
    for table_name in CORE_TABLES:
        columns = Base.metadata.tables[table_name].columns.keys()
        assert {"id", "created_at", "updated_at"}.issubset(columns)


def test_key_foreign_keys_are_registered() -> None:
    expected = {
        ("student_accounts", "user_id", "users"),
        ("student_accounts", "school_id", "schools"),
        ("student_preferences", "student_account_id", "student_accounts"),
        ("student_profiles", "student_account_id", "student_accounts"),
        ("resume_submissions", "student_account_id", "student_accounts"),
        ("recommendations", "student_account_id", "student_accounts"),
        ("recommendations", "student_profile_id", "student_profiles"),
        ("recommendations", "job_id", "jobs"),
        ("job_feedback", "recommendation_id", "recommendations"),
        ("recommendation_run_logs", "student_account_id", "student_accounts"),
    }
    actual: set[tuple[str, str, str]] = set()
    for table in Base.metadata.tables.values():
        for constraint in table.constraints:
            if not isinstance(constraint, ForeignKeyConstraint):
                continue
            for element in constraint.elements:
                actual.add((table.name, element.parent.name, element.column.table.name))
    assert expected.issubset(actual)
