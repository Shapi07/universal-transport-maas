"""Import a stopped LezdeZheT SQLite snapshot into an empty PostgreSQL database."""
import argparse
import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, select, text

from app.database import build_engine
from app.models import Base


def migrate(snapshot: Path, target):
    if target.dialect.name != "postgresql" or not snapshot.is_file():
        raise ValueError("Expected a SQLite file and a PostgreSQL target.")
    source = create_engine("sqlite:///" + snapshot.resolve().as_posix(), hide_parameters=True)
    try:
        with source.connect() as src, target.begin() as dst:
            src.exec_driver_sql("PRAGMA query_only=ON")
            src.exec_driver_sql("BEGIN")
            tables = set(inspect(src).get_table_names())
            if not {"users", "bookings", "route_segments"}.issubset(tables):
                raise ValueError("Unexpected source schema.")
            dst.execute(text("SELECT pg_advisory_xact_lock(310001)"))
            if inspect(dst).get_table_names():
                raise ValueError("Target schema must be empty.")
            Base.metadata.create_all(dst)
            for table in Base.metadata.sorted_tables:
                if table.name not in tables or table.name == "user_sessions":
                    continue
                for batch in src.execute(select(table)).mappings().partitions(250):
                    rows = [dict(row) for row in batch]
                    if table.name == "taxi_tracking":
                        for row in rows:
                            row.update(longitude=None, latitude=None, accuracy=None, updated_at=None)
                    dst.execute(table.insert(), rows)
                key = table.autoincrement_column
                if key is not None and not key.foreign_keys:
                    # Only use identifiers from the ORM metadata, never from the snapshot.
                    dst.execute(text(f"""
                        SELECT setval(pg_get_serial_sequence(:tbl, :pk),
                                      COALESCE(MAX("{key.name}"), 1), COUNT(*) > 0)
                        FROM "{table.name}"
                    """), {"tbl": table.name, "pk": key.name})
    finally:
        source.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    migrate(args.snapshot, build_engine(os.environ["DATABASE_URL"]))
    print("Import committed. Sign in again after startup.")
