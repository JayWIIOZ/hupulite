"""Crawler settings — keep polite defaults for Phase 1."""

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# Seconds between HTTP requests to the same host (news detail loop).
REQUEST_DELAY_SEC = 3.0

VOICE_BASE = "https://voice.hupu.com"
BBS_BASE = "https://bbs.hupu.com"
# 篮球资讯版 — 热帖（PC 列表）
BBS_NBA_NEWS_HOT_URL = f"{BBS_BASE}/502-hot"
NBA_GAMES_BASE = "https://nba.hupu.com"

DEFAULT_TIMEOUT_SEC = 20
