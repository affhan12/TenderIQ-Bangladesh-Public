"""Database connectivity check: ``python -m app.cli check-db`` (or ``python -m app.core.check_db``).

Read-only: prints the server version, the current Alembic revision and any existing
tables, so you can see what is already in ``tenderiq_db`` before running migrations.
"""

from sqlalchemy import inspect, text

from app.core.database import engine


def main() -> int:
    try:
        with engine.connect() as connection:
            version = connection.execute(text("SELECT VERSION()")).scalar()
            tables = sorted(inspect(connection).get_table_names())
            revision = None
            if "alembic_version" in tables:
                revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception as error:
        print("Database connection: FAILED")
        print("Error:", error.__class__.__name__, str(error).split("\n")[0])
        return 1
    print("Database connection: SUCCESS")
    print("Server version:", version)
    print("Database:", engine.url.database)
    print("Alembic revision:", revision or "(none - migrations not applied yet)")
    print(f"Existing tables ({len(tables)}):", ", ".join(tables) or "(none)")
    app_tables = [t for t in tables if t != "alembic_version"]
    if app_tables and not revision:
        print("WARNING: tables exist but no Alembic revision is recorded. Do not run `alembic upgrade head` until you have")
        print("         checked these tables; the migration creates tables and will stop if a table already exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
