"""Root entrypoint pointing to LezdeZheT Streamlit App."""
import runpy
from pathlib import Path

app_path = Path(__file__).parent / "lezdezhet_prototype" / "app.py"
runpy.run_path(str(app_path), run_name="__main__")
