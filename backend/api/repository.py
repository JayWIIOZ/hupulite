from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from api.db import with_db


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def meta_set(conn, key: str, value: str) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO cache_meta (key, value, updated_at) VALUES (?, ?, ?)",
        (key, value, _utc_now()),
    )


def meta_get(conn, key: str) -> str | None:
    row = conn.execute("SELECT value FROM cache_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def meta_value_get(key: str) -> str | None:

    def _read(conn):
        return meta_get(conn, key)

    return with_db(_read)


def meta_value_set(key: str, value: str) -> None:

    def _write(conn):
        meta_set(conn, key, value)
        conn.commit()

    with_db(_write)


def replace_news_list(conn, items: list[dict[str, Any]], fetched_at: str) -> None:
    conn.execute("DELETE FROM news_list_item")
    for i, row in enumerate(items):
        conn.execute(
            """
            INSERT INTO news_list_item (
              tid, sort_order, title, time_display, author_display,
              replies, views, source_url, voice_list_url, source_list_url, list_fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["tid"],
                i,
                row["title"],
                row.get("time_display"),
                row.get("author_display"),
                row.get("replies") or 0,
                row.get("views"),
                row.get("source_url"),
                row.get("voice_list_url"),
                row.get("source_list_url"),
                fetched_at,
            ),
        )


def list_news_items() -> tuple[list[dict[str, Any]], str | None, str | None]:

    def _read(conn):
        err = meta_get(conn, "news_list_error")
        at = meta_get(conn, "news_list_fetched_at")
        rows = conn.execute(
            """
            SELECT tid, sort_order, title, time_display, author_display, replies, views,
                   source_url, voice_list_url, source_list_url, list_fetched_at
            FROM news_list_item
            ORDER BY sort_order ASC
            """
        ).fetchall()
        items = [dict(r) for r in rows]
        return items, at, err or None

    return with_db(_read)


def upsert_news_detail(conn, detail: dict[str, Any], fetched_at: str) -> None:
    author_json = json.dumps(detail.get("author") or {}, ensure_ascii=False)
    images_json = json.dumps(detail.get("images") or [], ensure_ascii=False)
    replies_json = json.dumps(detail.get("thread_replies") or [], ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO news_detail (
          tid, title, author_json, content_html, published_display,
          replies, hits, images_json, replies_json, detail_fetched_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(tid) DO UPDATE SET
          title = excluded.title,
          author_json = excluded.author_json,
          content_html = excluded.content_html,
          published_display = excluded.published_display,
          replies = excluded.replies,
          hits = excluded.hits,
          images_json = excluded.images_json,
          replies_json = excluded.replies_json,
          detail_fetched_at = excluded.detail_fetched_at
        """,
        (
            detail["tid"],
            detail.get("title"),
            author_json,
            detail.get("content_html"),
            detail.get("published_display"),
            detail.get("replies"),
            detail.get("hits"),
            images_json,
            replies_json,
            fetched_at,
        ),
    )


def get_news_detail_row(tid: str) -> dict[str, Any] | None:

    def _read(conn):
        row = conn.execute("SELECT * FROM news_detail WHERE tid = ?", (tid,)).fetchone()
        return dict(row) if row else None

    return with_db(_read)


def detail_row_to_api(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "tid": row["tid"],
        "title": row["title"],
        "author": json.loads(row["author_json"] or "{}"),
        "published_display": row["published_display"],
        "content_html": row["content_html"],
        "images": json.loads(row["images_json"] or "[]"),
        "replies": row["replies"],
        "hits": row["hits"],
        "thread_replies": json.loads(row["replies_json"] or "[]"),
        "detail_fetched_at": row["detail_fetched_at"],
    }


def _is_ended_status(status: str | None) -> bool:
    if not status:
        return False
    return "已结束" in status


def delete_scores_before_game_date(conn, game_date: str) -> None:
    """清除非当前赛程日的缓存（换日后旧数据删除）。"""
    conn.execute("DELETE FROM score_game WHERE game_date < ?", (game_date,))


def scores_all_ended_for_date(conn, game_date: str) -> bool:
    rows = conn.execute(
        "SELECT status FROM score_game WHERE game_date = ?",
        (game_date,),
    ).fetchall()
    if not rows:
        return False
    return all(_is_ended_status(r["status"]) for r in rows)


def merge_score_games(conn, game_date: str, games: list[dict[str, Any]], batch_at: str) -> None:
    for g in games:
        gid = g.get("game_id")
        row = None
        if gid:
            row = conn.execute(
                "SELECT id, status FROM score_game WHERE game_date = ? AND game_id = ?",
                (game_date, gid),
            ).fetchone()
        if row is None and g.get("team_1") and g.get("team_2"):
            row = conn.execute(
                """
                SELECT id, status FROM score_game
                WHERE game_date = ? AND team_1 = ? AND team_2 = ?
                  AND (game_id IS NULL OR game_id = ?)
                ORDER BY id DESC LIMIT 1
                """,
                (game_date, g.get("team_1"), g.get("team_2"), gid or ""),
            ).fetchone()

        if row and _is_ended_status(row["status"]):
            continue

        vals = (
            game_date,
            gid,
            g.get("team_1"),
            g.get("team_2"),
            g.get("team_1_logo"),
            g.get("team_2_logo"),
            g.get("team_1_slug"),
            g.get("team_2_slug"),
            g.get("score_1"),
            g.get("score_2"),
            g.get("status"),
            g.get("live_period"),
            g.get("live_clock"),
            batch_at,
        )

        if row:
            conn.execute(
                """
                UPDATE score_game SET
                  game_id = COALESCE(?, game_id),
                  team_1 = ?, team_2 = ?,
                  team_1_logo = COALESCE(?, team_1_logo),
                  team_2_logo = COALESCE(?, team_2_logo),
                  team_1_slug = COALESCE(?, team_1_slug),
                  team_2_slug = COALESCE(?, team_2_slug),
                  score_1 = ?, score_2 = ?, status = ?,
                  live_period = ?, live_clock = ?, batch_fetched_at = ?
                WHERE id = ?
                """,
                (
                    gid,
                    g.get("team_1"),
                    g.get("team_2"),
                    g.get("team_1_logo"),
                    g.get("team_2_logo"),
                    g.get("team_1_slug"),
                    g.get("team_2_slug"),
                    g.get("score_1"),
                    g.get("score_2"),
                    g.get("status"),
                    g.get("live_period"),
                    g.get("live_clock"),
                    batch_at,
                    row["id"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO score_game (
                  game_date, game_id, team_1, team_2,
                  team_1_logo, team_2_logo, team_1_slug, team_2_slug,
                  score_1, score_2, status, live_period, live_clock, batch_fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                vals,
            )


def get_scores(game_date: str) -> tuple[dict[str, Any] | None, str | None]:

    def _read(conn):
        err = meta_get(conn, "scores_error")
        rows = conn.execute(
            """
            SELECT game_id, team_1, team_2, team_1_logo, team_2_logo, team_1_slug, team_2_slug,
                   score_1, score_2, status, live_period, live_clock, batch_fetched_at
            FROM score_game
            WHERE game_date = ?
            ORDER BY id ASC
            """,
            (game_date,),
        ).fetchall()
        if not rows:
            return {"date": game_date, "fetched_at": None, "games": []}, err or None
        batch_at = rows[0]["batch_fetched_at"]
        games = [
            {
                "game_id": r["game_id"],
                "team_1": r["team_1"],
                "team_2": r["team_2"],
                "team_1_logo": r["team_1_logo"],
                "team_2_logo": r["team_2_logo"],
                "team_1_slug": r["team_1_slug"],
                "team_2_slug": r["team_2_slug"],
                "score_1": r["score_1"],
                "score_2": r["score_2"],
                "status": r["status"],
                "live_period": r["live_period"],
                "live_clock": r["live_clock"],
            }
            for r in rows
        ]
        return {
            "date": game_date,
            "fetched_at": batch_at,
            "games": games,
        }, err or None

    return with_db(_read)


# Legacy helper name used by older sync code paths (replaced by merge_score_games)
def replace_scores_for_date(conn, game_date: str, games: list[dict[str, Any]], batch_at: str) -> None:
    conn.execute("DELETE FROM score_game WHERE game_date = ?", (game_date,))
    for g in games:
        conn.execute(
            """
            INSERT INTO score_game (
              game_date, game_id, team_1, team_2,
              team_1_logo, team_2_logo, team_1_slug, team_2_slug,
              score_1, score_2, status, live_period, live_clock, batch_fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                game_date,
                g.get("game_id"),
                g.get("team_1"),
                g.get("team_2"),
                g.get("team_1_logo"),
                g.get("team_2_logo"),
                g.get("team_1_slug"),
                g.get("team_2_slug"),
                g.get("score_1"),
                g.get("score_2"),
                g.get("status"),
                g.get("live_period"),
                g.get("live_clock"),
                batch_at,
            ),
        )
