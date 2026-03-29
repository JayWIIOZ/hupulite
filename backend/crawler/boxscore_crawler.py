"""Parse NBA boxscore (数据统计) from nba.hupu.com/games/boxscore/{id}."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests
from bs4 import BeautifulSoup

from crawler.config import DEFAULT_TIMEOUT_SEC, NBA_GAMES_BASE, USER_AGENT
from crawler.score_crawler import boxscore_url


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


def fetch_boxscore_html(session: requests.Session, game_id: str) -> str:
    url = boxscore_url(game_id)
    r = session.get(url, timeout=DEFAULT_TIMEOUT_SEC)
    r.raise_for_status()
    return r.text


def _meta_from_soup(soup: BeautifulSoup) -> dict[str, str | None]:
    out: dict[str, str | None] = {"arena": None, "duration": None, "started_at": None}
    for p in soup.find_all("p"):
        t = p.get_text(strip=True)
        if not t:
            continue
        if t.startswith("开赛："):
            out["started_at"] = t.removeprefix("开赛：").strip()
        elif t.startswith("耗时："):
            out["duration"] = t.removeprefix("耗时：").strip()
        elif t.startswith("球馆："):
            out["arena"] = t.removeprefix("球馆：").strip()
    return out


def _parse_quarter_table(table) -> dict[str, Any]:
    rows_out: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
        if cells:
            rows_out.append(cells)
    return {"rows": rows_out}


def _parse_player_table(table, team_title: str) -> dict[str, Any]:
    trs = table.find_all("tr")
    if not trs:
        return {"team_title": team_title, "headers": [], "starters": [], "bench": [], "team_totals": None}

    headers = [c.get_text(strip=True) for c in trs[0].find_all(["th", "td"])]
    starters: list[dict[str, Any]] = []
    bench: list[dict[str, Any]] = []
    mode: str = "starters"
    team_totals: list[str] | None = None

    for tr in trs[1:]:
        cells_td = tr.find_all(["th", "td"])
        cells = [c.get_text(strip=True) for c in cells_td]
        if not cells:
            continue
        first = cells[0]
        if first == "替补":
            mode = "bench"
            continue
        if first in ("统计", "命中率"):
            if first == "统计":
                team_totals = cells
            continue
        if len(cells) < 3:
            continue
        first_cell = cells_td[0]
        link = first_cell.find("a")
        href = link.get("href") if link else None
        row = {"name": first, "player_url": href, "cells": cells}
        if mode == "starters":
            starters.append(row)
        else:
            bench.append(row)

    return {
        "team_title": team_title,
        "headers": headers,
        "starters": starters,
        "bench": bench,
        "team_totals": team_totals,
    }


def parse_boxscore_html(html: str, game_id: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    title_el = soup.find("title")
    page_title = title_el.get_text(strip=True) if title_el else None
    tables = soup.find_all("table")
    if len(tables) < 3:
        raise ValueError("boxscore page missing expected tables")

    quarter_summary = _parse_quarter_table(tables[0])
    meta = _meta_from_soup(soup)
    teams: list[dict[str, Any]] = []
    for t in tables[1:]:
        h2 = t.find_previous("h2")
        team_title = h2.get_text(strip=True) if h2 else "球队"
        teams.append(_parse_player_table(t, team_title))

    return {
        "game_id": game_id,
        "source_url": boxscore_url(game_id),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "page_title": page_title,
        "meta": meta,
        "quarter_summary": quarter_summary,
        "teams": teams,
    }


def fetch_boxscore(session: requests.Session | None = None, game_id: str = "") -> dict[str, Any]:
    session = session or _session()
    html = fetch_boxscore_html(session, game_id)
    return parse_boxscore_html(html, game_id)
