"""Tests for clean screen-reader support (no eSpeak NG) and Stage 1 usability findings (F01-F05)."""

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

from app import database
from app.database import DEMO_PASSWORD
from app.models import RouteSegment, User
from app.services.auth import sign_in
from app.services.booking import create_passenger_booking
from app.services.disruption_engine import handle_segment_delay


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"


def test_no_espeak_or_in_app_audio_playback():
    speech_py = (ROOT / "app" / "views" / "speech.py").read_text(encoding="utf-8")
    passenger_ui = (ROOT / "app" / "views" / "passenger_ui.py").read_text(encoding="utf-8")

    for forbidden in ("espeak", "TemporaryDirectory", "speechSynthesis", "<audio", "render_speech"):
        assert forbidden not in speech_py
        assert forbidden not in passenger_ui


def test_wcag_and_stage1_usability_findings_in_passenger_ui(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'ui_a11y.db').as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine, autoflush=False))
    database.init_db()

    with database.get_db_context() as db:
        passenger = db.query(User).filter_by(email="passenger@demo.lezdezhet.test").one()
        routes = db.query(RouteSegment).order_by(RouteSegment.id).all()
        create_passenger_booking(db, passenger.id, [r.id for r in routes[:3]])
        admin_token = sign_in(db, "testadmin@demo.lezdezhet.test", DEMO_PASSWORD)
        handle_segment_delay(db, routes[0].id, 15, reason="Track work", token=admin_token)

    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.text_input[0].set_value("passenger@demo.lezdezhet.test")
    app.text_input[1].set_value(DEMO_PASSWORD)
    next(b for b in app.button if b.label == "Sign in").click().run()
    assert not app.exception
    assert app.selectbox(key="city_from").value == "ЖК Сункар"
    assert app.selectbox(key="city_to").value == "Аэропорт"
    assert any("Автовокзал Сапар" in note.value for note in app.info)
    assert app.selectbox(key="city_map").value == "trip"
    assert app.get("deck_gl_json_chart")
    app.selectbox(key="city_to").select("Пятак").run()
    assert any("184 m" in c.value and "3 min" in c.value for c in app.caption)
    app.radio(key="walk_zoom").set_value("Автовокзал Сапар").run()
    assert not app.exception and app.get("deck_gl_json_chart")
    app.selectbox(key="city_to").select("Аэропорт").run()
    app.selectbox(key="city_map").select("24").run()
    assert not app.exception
    assert app.selectbox(key="city_map").value == "24"
    app.selectbox(key="city_limit").select(0).run()
    assert not app.exception
    assert any("No routes match" in note.value for note in app.info)

    # F04: Explicit KZ / RU / EN labels in header language selector
    lang_options = app.selectbox(key="language").options
    assert set(lang_options) == {"EN · English", "KZ · Қазақша", "RU · Русский"}

    # F01: Luggage and mobility pace checkboxes directly visible without hidden drawer
    assert app.checkbox(key="p_luggage").label == "Heavy luggage"
    assert app.checkbox(key="p_mobility").label == "Allow more walking time"

    # F02, F03, F05 & WCAG 2.1 AA checks in rendered HTML
    html_blobs = "\n".join(el.value for el in app.get("html"))
    assert 'aria-live="polite"' in html_blobs
    assert "No Extra Fee (0 KZT)" in html_blobs
    assert "<del aria-label=\"Previous pickup time\">" in html_blobs
    assert 'class="maas-pass-times"' in html_blobs
    assert 'alt="Single Journey Pass QR code for MAAS-' in html_blobs

    # F05: Clear passenger cancellation copy (no technical "rollback")
    assert any("Cancel trip and return full simulated fare" in c.value for c in app.caption)
    assert not any("rollback" in c.value.lower() for c in app.caption)

    # Touch target CSS >= 44x44px
    theme_css = (ROOT / "app" / "views" / "passenger_theme.html").read_text(encoding="utf-8")
    assert "min-height: 44px; min-width: 44px;" in theme_css

    engine.dispose()


def test_city_checkout_ui(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'city.db'}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine, autoflush=False))
    database.init_db()
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.text_input[0].set_value("passenger@demo.lezdezhet.test")
    app.text_input[1].set_value(DEMO_PASSWORD)
    next(b for b in app.button if b.label == "Sign in").click().run()
    assert not app.exception
    assert len(app.selectbox(key="city_departure").options) == 3
    next(b for b in app.button if b.label.startswith("Simulate payment and get QR")).click().run()
    assert not app.exception
    assert any("Your QR is in My passes" in el.value for el in app.success)
    html = " ".join(el.value for el in app.get("html"))
    assert "Single Journey Pass QR code" in html
    assert "№ 46" in html and "№ 8" in html
    assert not any(b.label.startswith("Simulate payment and get QR") for b in app.button)
