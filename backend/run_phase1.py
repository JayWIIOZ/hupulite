#!/usr/bin/env python3
"""
Phase 1 smoke run: write sample JSON under backend/samples/.

Usage (from repo root or backend/):
  cd backend && pip install -r requirements.txt && python run_phase1.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from crawler.news_crawler import _session as news_session
from crawler.news_crawler import fetch_bbs_502_hot_posts, fetch_news_detail
from crawler.score_crawler import _session as score_session
from crawler.score_crawler import fetch_nba_scores

BACKEND_ROOT = Path(__file__).resolve().parent
SAMPLES = BACKEND_ROOT / "samples"


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    SAMPLES.mkdir(parents=True, exist_ok=True)

    ns = news_session()
    news_list = fetch_bbs_502_hot_posts(ns, limit=10)
    _write_json(SAMPLES / "news_list.json", news_list)

    first_tid = next((x["tid"] for x in news_list if x.get("tid")), None)
    if not first_tid:
        print("No thread id in first page — cannot write news_detail sample.", file=sys.stderr)
        return 1

    detail = fetch_news_detail(ns, first_tid)
    _write_json(SAMPLES / f"news_detail_{first_tid}.json", detail)

    ss = score_session()
    scores = fetch_nba_scores(ss)
    _write_json(SAMPLES / "scores.json", scores)

    print(f"Wrote {SAMPLES / 'news_list.json'} ({len(news_list)} items)")
    print(f"Wrote {SAMPLES / f'news_detail_{first_tid}.json'}")
    print(f"Wrote {SAMPLES / 'scores.json'} ({len(scores['games'])} games)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
