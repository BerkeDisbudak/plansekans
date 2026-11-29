"""Keep local runtime data outside source control and preserve existing studios."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEGACY_WORK = ROOT.parent.parent / "work"
LEGACY_LAYOUT = ROOT.parent.name == "outputs" and (LEGACY_WORK / "atolye-data" / "studio.sqlite3").is_file()
WORK = Path(os.environ.get("ATOLYE_WORK_HOME", LEGACY_WORK if LEGACY_LAYOUT else ROOT / ".plansekans"))
DATA = Path(os.environ.get("ATOLYE_DATA", WORK / "atolye-data"))
