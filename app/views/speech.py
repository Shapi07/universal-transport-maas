"""Clean semantic text formatting for screen-reader itinerary summaries (no audio/TTS)."""

from app.views.i18n import tr


def route_step(mode: str, departure: str, origin: str, arrival: str, destination: str) -> str:
    """Formats a clear, screen-reader-friendly step description for a journey leg."""
    return tr(
        "{mode}. Depart at {departure} from {origin}. Arrive at {arrival} at {destination}.",
        mode=tr(mode.title()),
        departure=departure,
        origin=tr(origin),
        arrival=arrival,
        destination=tr(destination),
    )
