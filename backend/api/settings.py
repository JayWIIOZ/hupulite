from __future__ import annotations

import os
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("HUPLITE_DATA_DIR", str(BACKEND_ROOT / "data")))
DB_PATH = Path(os.environ.get("HUPLITE_DB_PATH", str(DATA_DIR / "app.db")))
API_HOST = os.environ.get("HUPLITE_API_HOST", "127.0.0.1")
API_PORT = int(os.environ.get("HUPLITE_API_PORT", "8765"))

NEWS_LIST_REFRESH_MINUTES = int(os.environ.get("HUPLITE_NEWS_REFRESH_MINUTES", "30"))
SCORES_REFRESH_SECONDS = int(os.environ.get("HUPLITE_SCORES_REFRESH_SECONDS", "60"))
SCORES_REFRESH_JITTER = int(os.environ.get("HUPLITE_SCORES_JITTER", "8"))
DETAIL_MAX_AGE_MINUTES = int(os.environ.get("HUPLITE_DETAIL_MAX_AGE_MINUTES", "30"))
