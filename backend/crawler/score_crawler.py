"""Parse NBA scores from nba.hupu.com/games (PC HTML, server-rendered)."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any

import requests
from bs4 import BeautifulSoup

from crawler.config import DEFAULT_TIMEOUT_SEC, NBA_GAMES_BASE, USER_AGENT

_BOXSCORE_RE = re.compile(r"/games/boxscore/(\d+)")
_TEAM_SLUG_RE = re.compile(r"/teams/([^/\"?#]+)", re.I)


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
    )
    return s


def games_url_for_date(d: date | None = None) -> str:
    d = d or date.today()
    return f"{NBA_GAMES_BASE}/games/{d.isoformat()}"


def boxscore_url(game_id: str) -> str:
    return f"{NBA_GAMES_BASE}/games/boxscore/{game_id}"


def fetch_games_html(session: requests.Session, d: date | None = None) -> str:
    url = games_url_for_date(d)
    r = session.get(url, timeout=DEFAULT_TIMEOUT_SEC)
    r.raise_for_status()
    return r.text


def _parse_live_from_team_vs_b(team_vs_b_el) -> tuple[str | None, str | None, str | None]:
    """
    从赛程卡 team_vs_b 解析节次、剩余时间与展示用状态文案。
    已结束/未开始/延期：无节次与时间；进行中常见 span.a 为时钟、span.b 为节次（或合并在一处）。
    """
    if not team_vs_b_el:
        return None, None, None
    span_a = team_vs_b_el.select_one("span.a")
    span_b = team_vs_b_el.select_one("span.b")
    t_a = span_a.get_text(strip=True) if span_a else ""
    t_b = span_b.get_text(strip=True) if span_b else ""
    full = f"{t_a} {t_b}".strip() if (t_a or t_b) else ""
    if not full:
        return None, None, None
    if "已结束" in full or "未开始" in full or "延期" in full:
        return None, None, t_b or full
    clock_m = re.search(r"\b(\d{1,2}:\d{2})\b", full)
    live_clock = clock_m.group(1) if clock_m else None
    live_period: str | None = None
    pm = re.search(r"第\s*([一二三四五六七八九十0-9]+)\s*节", full)
    if pm:
        live_period = f"第{pm.group(1)}节"
    elif "加时" in full:
        live_period = "加时"
    status_line = full
    if live_clock and live_period and live_clock not in t_b and live_period not in t_a:
        status_line = f"{live_period} {live_clock}".strip()
    elif t_b and not t_a:
        status_line = t_b
    elif t_a and t_b:
        status_line = f"{t_a} {t_b}".strip()
    return live_period, live_clock, status_line


def parse_games_html(html: str) -> list[dict[str, Any]]:
    """
    Extract card-style games from the game center page.
    Each block: two teams, scores (if present), status text, optional game id.
    """
    soup = BeautifulSoup(html, "html.parser")
    games: list[dict[str, Any]] = []

    for vs in soup.select("div.team_vs"):
        border = vs.find_parent("div", class_="border_a")
        if border is None:
            continue

        def side(selector: str) -> tuple[str | None, int | None, str | None, str | None]:
            block = vs.select_one(selector)
            if not block:
                return None, None, None, None
            num_el = block.select_one("span.num")
            name_el = block.select_one(".txt a")
            name = name_el.get_text(strip=True) if name_el else None
            href = name_el.get("href", "") if name_el else ""
            slug_m = _TEAM_SLUG_RE.search(href)
            team_slug = slug_m.group(1) if slug_m else None
            img_el = block.select_one(".img img")
            logo = None
            if img_el and img_el.get("src"):
                logo = img_el["src"].strip()
                if logo.startswith("//"):
                    logo = "https:" + logo
            score = None
            if num_el:
                raw = num_el.get_text(strip=True)
                if raw.isdigit():
                    score = int(raw)
            return name, score, logo, team_slug

        team_1, score_1, logo_1, slug_1 = side(".team_vs_a_1")
        team_2, score_2, logo_2, slug_2 = side(".team_vs_a_2")
        team_vs_b = vs.select_one(".team_vs_b")
        live_period, live_clock, status_parsed = _parse_live_from_team_vs_b(team_vs_b)
        status = status_parsed

        game_id: str | None = None
        for a in border.select('a[href*="boxscore"]'):
            m = _BOXSCORE_RE.search(a.get("href", ""))
            if m:
                game_id = m.group(1)
                break

        if not team_1 and not team_2:
            continue

        games.append(
            {
                "game_id": game_id,
                "team_1": team_1,
                "team_2": team_2,
                "team_1_logo": logo_1,
                "team_2_logo": logo_2,
                "team_1_slug": slug_1,
                "team_2_slug": slug_2,
                "score_1": score_1,
                "score_2": score_2,
                "status": status,
                "live_period": live_period,
                "live_clock": live_clock,
            }
        )

    return games


def fetch_nba_scores(session: requests.Session | None = None, d: date | None = None) -> dict[str, Any]:
    """Fetch and parse scores for the given calendar day (default: today)."""
    session = session or _session()
    day = d or date.today()
    html = fetch_games_html(session, day)
    games = parse_games_html(html)
    return {
        "date": day.isoformat(),
        "source_url": games_url_for_date(day),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "games": games,
    }
