from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api import repository, sync_jobs
from api.db import init_schema
from api.settings import (
    API_HOST,
    API_PORT,
    DETAIL_MAX_AGE_MINUTES,
    NEWS_LIST_REFRESH_MINUTES,
    SCORES_REFRESH_JITTER,
    SCORES_REFRESH_SECONDS,
)
from crawler.boxscore_crawler import fetch_boxscore
from crawler.score_crawler import _session as score_session
from crawler.score_crawler import games_url_for_date

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
log = logging.getLogger("hupulite.api")

_scheduler: BackgroundScheduler | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    init_schema()
    log.info("running initial crawl sync…")
    await asyncio.to_thread(sync_jobs.sync_news_list)
    await asyncio.to_thread(sync_jobs.sync_scores)
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        sync_jobs.sync_news_list,
        "interval",
        minutes=NEWS_LIST_REFRESH_MINUTES,
        id="news_list",
        max_instances=1,
        coalesce=True,
    )
    _scheduler.add_job(
        sync_jobs.sync_scores,
        "interval",
        seconds=SCORES_REFRESH_SECONDS,
        id="scores",
        max_instances=1,
        coalesce=True,
        jitter=SCORES_REFRESH_JITTER,
    )
    _scheduler.start()
    log.info(
        "scheduler started: news every %s min, scores every %ss (jitter %ss)",
        NEWS_LIST_REFRESH_MINUTES,
        SCORES_REFRESH_SECONDS,
        SCORES_REFRESH_JITTER,
    )
    yield
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
    log.info("scheduler stopped")


app = FastAPI(title="HupuLite API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(127\.0\.0\.1|localhost)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "HEAD", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/news")
def get_news():
    items, fetched_at, err = repository.list_news_items()
    return {
        "items": items,
        "list_fetched_at": fetched_at,
        "error": err,
    }


@app.get("/news/{tid}")
def get_news_detail(tid: str):
    if not tid.isdigit():
        raise HTTPException(status_code=400, detail="invalid tid")
    try:
        return sync_jobs.ensure_news_detail(tid, DETAIL_MAX_AGE_MINUTES)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        log.exception("detail fetch failed tid=%s", tid)
        raise HTTPException(status_code=502, detail="upstream fetch failed") from e


@app.get("/scores")
def get_scores(date_param: str | None = Query(None, alias="date")):
    if date_param:
        try:
            d = date.fromisoformat(date_param)
        except ValueError:
            raise HTTPException(status_code=400, detail="invalid date, use YYYY-MM-DD")
        game_date = d.isoformat()
    else:
        game_date = date.today().isoformat()
    payload, err = repository.get_scores(game_date)
    payload["source_url"] = games_url_for_date(date.fromisoformat(game_date))
    payload["error"] = err
    return payload


@app.get("/scores/boxscore/{game_id}")
def get_boxscore(game_id: str):
    """实时拉取虎扑数据统计页（与 PC 站 `nba.hupu.com/games/boxscore/{id}` 一致）。"""
    if not game_id.isdigit():
        raise HTTPException(status_code=400, detail="invalid game_id")
    try:
        session = score_session()
        return fetch_boxscore(session, game_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        log.exception("boxscore fetch failed game_id=%s", game_id)
        raise HTTPException(status_code=502, detail="upstream fetch failed") from e


def run() -> None:
    import uvicorn

    uvicorn.run(
        "api.main:app",
        host=API_HOST,
        port=API_PORT,
        reload=False,
    )


if __name__ == "__main__":
    run()
