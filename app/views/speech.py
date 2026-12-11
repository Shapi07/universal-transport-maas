"""Build the localized spoken summary and mount a keyboard-accessible control."""

from base64 import b64encode
from html import escape
import os
from pathlib import Path
from shutil import which
from string import Template
import subprocess
from tempfile import TemporaryDirectory

import streamlit as st
from streamlit.components.v1 import html

from app.views.i18n import tr

_SPEECH_TEMPLATE = Template(Path(__file__).with_name("route_speech.html").read_text(encoding="ascii"))
_SPEECH_LOCALES = {"kk": "kk-KZ", "ru": "ru-RU", "en": "en-US"}


@st.cache_data(show_spinner=False, max_entries=48)
def _local_audio(executable: str, language: str, text: str) -> str:
    voice = {"kk": "kk", "ru": "ru", "en": "en-us"}[language]
    try:
        with TemporaryDirectory(prefix="lezdezhet-speech-") as directory:
            wav = Path(directory) / "speech.wav"
            subprocess.run(
                [executable, "--stdin", "-b", "1", "-v", voice, "-s", "155", "-w", str(wav)],
                input=text.encode("utf-8"), capture_output=True, timeout=5, check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            return b64encode(wav.read_bytes()).decode("ascii")
    except (OSError, subprocess.SubprocessError):
        return ""


def route_step(mode: str, departure: str, origin: str, arrival: str, destination: str) -> str:
    return tr(
        "{mode}. Depart at {departure} from {origin}. Arrive at {arrival} at {destination}.",
        mode=tr(mode.title()), departure=departure, origin=tr(origin),
        arrival=arrival, destination=tr(destination),
    )


def render_speech(label: str, title: str, steps: list[str]) -> None:
    language = st.session_state.get("language", "en")
    text = " ".join([title, *steps])
    executable = os.getenv("LEZDEZHET_ESPEAK") or which("espeak-ng")
    fields = {
        "language": _SPEECH_LOCALES[language],
        "contrast": str(bool(st.session_state.get("high_contrast", False))).lower(),
        "speech": text,
        "audio_data": _local_audio(executable, language, text) if executable else "",
        "listen": tr(label),
        "stop": tr("Stop reading"),
        "unavailable": tr("This browser does not support speech playback."),
        "no_voice": tr("No voice for this language is available. Add one in your device or browser settings."),
        "failed": tr("Speech playback failed. Try another browser or device voice."),
    }
    content = _SPEECH_TEMPLATE.substitute({key: escape(value, quote=True) for key, value in fields.items()})
    if hasattr(st, "iframe"):
        st.iframe(content, alt=fields["listen"])
    else:
        html(content, height=108)
