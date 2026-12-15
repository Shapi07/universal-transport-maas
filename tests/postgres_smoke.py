"""Standalone PostgreSQL test. Uses a new local pgserver instance only."""
from pathlib import Path
from tempfile import TemporaryDirectory

import pgserver
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import api
from app.database import get_db, build_engine, init_db
from app.models import UserSession, Booking, User
from tools.migrate_sqlite import migrate
from test_storage import test_restart_and_favorites
from test_driver import test_competing_drivers
from test_taxi import test_home_pickup


def run_test(engine, test):
    def session():
        with Session(engine) as db:
            yield db
    api.init_db = lambda: init_db(engine)
    api.app.dependency_overrides[get_db] = session
    with TestClient(api.app) as client:
        test(client, engine)
    api.app.dependency_overrides.clear()
    engine.dispose()


def run():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        directory = root / "postgres"
        directory.mkdir()
        server = pgserver.get_server(directory)
        try:
            target = build_engine(server.get_uri())
            source = root / "sample.db"
            sqlite = build_engine("sqlite:///" + source.as_posix())
            run_test(sqlite, test_restart_and_favorites)
            migrate(source, target)
            with Session(target) as db:
                assert db.scalar(select(func.count()).select_from(UserSession)) == 0
                ticket = db.scalar(select(Booking))
                assert ticket.legs and ticket.qr_code_payload
                assert db.scalar(select(func.count()).select_from(User)) == 5
                with Session(sqlite) as original:
                    assert original.get(Booking,ticket.id).qr_code_payload == ticket.qr_code_payload
            try:
                migrate(source, target)
            except ValueError as exc:
                assert "empty" in str(exc)
            else:
                raise AssertionError("Import accepted non-empty target")
            run_test(target, test_restart_and_favorites)
            run_test(target, lambda client, _: test_home_pickup(client))
            with Session(target) as db:
                assert db.scalar(select(func.count()).select_from(Booking)) == 3
            run_test(target, test_competing_drivers)
            print("PostgreSQL migration, restart, account, favorites, QR and taxi passed",flush=True)
            target.dispose()
            sqlite.dispose()
        finally:
            server.cleanup()


if __name__ == "__main__":
    run()
