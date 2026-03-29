from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any

from api import repository
from api.db import with_db
from crawler.news_crawler import _session as news_session
from crawler.news_crawler import fetch_bbs_502_hot_posts, fetch_news_detail
from crawler.score_crawler import _session as score_session
from crawler.score_crawler import fetch_nba_scores

log = logging.getLogger("hupulite.sync")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sync_news_list() -> None:
    """Refresh 502-hot top 10 into SQLite."""
    try:
        session = news_session()
        items = fetch_bbs_502_hot_posts(session, limit=10)
        fetched_at = _utc_now()

        def _write(conn):
            repository.replace_news_list(conn, items, fetched_at)
            repository.meta_set(conn, "news_list_fetched_at", fetched_at)
            repository.meta_set(conn, "news_list_error", "")
            conn.commit()

        with_db(_write)
        log.info("news list synced: %s items", len(items))
    except Exception:
        log.exception("news list sync failed")
        try:

            def _err(conn):
                repository.meta_set(conn, "news_list_error", "sync_failed")
                conn.commit()

            with_db(_err)
        except Exception:
            log.exception("failed to persist news_list_error")


def sync_scores(day: date | None = None) -> None:
    """
    比分：换日清除旧缓存；若当日场次均已「已结束」则不再请求虎扑；
    否则拉取并合并更新（已结束场次行冻结不再覆盖）。
    """
    d = day or date.today()
    game_date = d.isoformat()

    def _write(conn):
        repository.delete_scores_before_game_date(conn, game_date)

        if repository.scores_all_ended_for_date(conn, game_date):
            log.info("scores: skip remote fetch (all ended) for %s", game_date)
            repository.meta_set(conn, "scores_error", "")
            conn.commit()
            return

        try:
            session = score_session()
            payload: dict[str, Any] = fetch_nba_scores(session, d)
            batch_at = payload["fetched_at"]
            games = payload.get("games") or []
            repository.merge_score_games(conn, game_date, games, batch_at)
            repository.meta_set(conn, "scores_fetched_at", batch_at)
            repository.meta_set(conn, "scores_error", "")
            repository.meta_set(conn, "scores_game_date", game_date)
            conn.commit()
            log.info("scores synced: %s games on %s", len(games), game_date)
        except Exception:
            log.exception("scores sync failed")
            repository.meta_set(conn, "scores_error", "sync_failed")
            conn.commit()

    with_db(_write)


def _detail_bbs_merge_meta_key(tid: str) -> str:
    return f"detail_bbs_merge_v1:{tid}"


def _should_one_time_reply_gap_refill(row: dict[str, Any]) -> bool:
    """旧缓存只有 3 条 SSR 高亮但总回复很多时，触发一次 voice+bbs 合并抓取。"""
    rj = row.get("replies_json")
    if not rj:
        return False
    try:
        arr = json.loads(rj)
    except json.JSONDecodeError:
        return False
    if not isinstance(arr, list):
        return False
    try:
        n = int(str(row.get("replies")).strip() or "0")
    except ValueError:
        n = 0
    return len(arr) <= 3 and n > len(arr) + 5


def _row_needs_reply_backfill(row: dict[str, Any]) -> bool:
    """
    升级或早期版本写入的详情可能没有 replies_json；或帖有回复但缓存里评论 JSON 仍为空。
    若仍按「新鲜」直接返回缓存，评论区会一直空白。
    """
    rj = row.get("replies_json")
    if rj is None:
        return True
    s = str(rj).strip()
    if s in ("", "[]", "null"):
        rep = row.get("replies")
        try:
            n = int(str(rep).strip()) if rep is not None else 0
        except ValueError:
            n = 0
        return n > 0
    return False


def detail_is_fresh(detail_fetched_at: str, max_age_minutes: int) -> bool:
    try:
        t = datetime.fromisoformat(detail_fetched_at.replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - t < timedelta(minutes=max_age_minutes)
    except Exception:
        return False


def ensure_news_detail(tid: str, max_age_minutes: int) -> dict[str, Any]:
    """
    Return API-shaped detail dict, fetching remote if missing or stale.
    """
    row = repository.get_news_detail_row(tid)
    merge_key = _detail_bbs_merge_meta_key(tid)
    has_merge_marker = repository.meta_value_get(merge_key)
    gap_refill = (
        not has_merge_marker
        and row is not None
        and detail_is_fresh(row["detail_fetched_at"], max_age_minutes)
        and not _row_needs_reply_backfill(row)
        and _should_one_time_reply_gap_refill(row)
    )
    if (
        row
        and detail_is_fresh(row["detail_fetched_at"], max_age_minutes)
        and not _row_needs_reply_backfill(row)
        and not gap_refill
    ):
        return repository.detail_row_to_api(row)

    session = news_session()
    detail = fetch_news_detail(session, tid)
    fetched_at = _utc_now()

    def _write(conn):
        repository.upsert_news_detail(conn, detail, fetched_at)
        conn.commit()

    with_db(_write)
    repository.meta_value_set(merge_key, "1")
    row2 = repository.get_news_detail_row(tid)
    assert row2 is not None
    return repository.detail_row_to_api(row2)
