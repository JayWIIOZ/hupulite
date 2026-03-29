"""NBA 资讯：bbs 热帖列表（HTML）+ voice 详情（__NEXT_DATA__）。"""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from crawler.config import (
    BBS_BASE,
    BBS_NBA_NEWS_HOT_URL,
    DEFAULT_TIMEOUT_SEC,
    REQUEST_DELAY_SEC,
    USER_AGENT,
    VOICE_BASE,
)
from crawler.next_data import extract_next_data

_BBS_HTML_RE = re.compile(r"/(\d+)\.html?$", re.I)
_BBS_PATH_RE = re.compile(r"/bbs/(\d+)(?:/|$|\?)", re.I)
_BBS_LIST_HREF_RE = re.compile(r"^/(\d+)\.html$")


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


def extract_tid_from_voice_url(url: str | None) -> str | None:
    """Return BBS thread id for voice/bbs URLs; None for app deep links or missing."""
    if not url or not url.startswith("http"):
        return None
    path = urlparse(url).path or ""
    m = _BBS_PATH_RE.search(path)
    if m:
        return m.group(1)
    m = _BBS_HTML_RE.search(path)
    if m:
        return m.group(1)
    return None


def normalize_content_html(html: str) -> str:
    """
    Fix images that fail in desktop WebView: protocol-relative URLs, hotlink referrer checks.
    """
    if not html:
        return html
    out = html.replace('src="//', 'src="https://').replace("src='//", "src='https://")
    out = out.replace('href="//', 'href="https://').replace("href='//", "href='https://")
    out = re.sub(
        r"<img\s+",
        '<img loading="lazy" referrerpolicy="no-referrer" ',
        out,
        flags=re.I,
    )
    return out


def _safe_int(v: Any) -> int:
    if v is None:
        return 0
    s = str(v).strip().split()[0] if str(v).strip() else ""
    return int(s) if s.isdigit() else 0


def _parse_light_count(row: dict[str, Any]) -> int:
    for key in ("allLightCount", "light"):
        v = row.get(key)
        if v is None:
            continue
        try:
            return int(str(v).strip())
        except ValueError:
            continue
    return 0


def _reply_item_from_row(
    r: dict[str, Any],
    *,
    force_highlight: bool | None,
) -> dict[str, Any] | None:
    """force_highlight: True/False 固定；None 表示按亮数 >=1 判定高亮。"""
    pid = str(r.get("pid") or "").strip()
    if not pid:
        return None
    u = r.get("user") or {}
    lc = _parse_light_count(r)
    if force_highlight is None:
        is_h = lc >= 1
    else:
        is_h = bool(force_highlight)
    return {
        "pid": pid,
        "username": u.get("username"),
        "avatar": u.get("header"),
        "content_html": normalize_content_html((r.get("content") or "").strip()),
        "light_count": lc,
        "sub_replies": _safe_int(r.get("replies")),
        "time_display": r.get("createDt"),
        "is_highlight": is_h,
    }


def extract_thread_replies(page_props: dict[str, Any]) -> list[dict[str, Any]]:
    """
    合并 initialRepliesData 下多种列表（各页字段名略有差异），按 pid 去重后按亮数排序。
    """
    ir = page_props.get("initialRepliesData") or {}
    raw: list[dict[str, Any]] = []

    def extend(rows: list[Any] | None, force_highlight: bool | None) -> None:
        if not rows:
            return
        for r in rows:
            if not isinstance(r, dict):
                continue
            item = _reply_item_from_row(r, force_highlight=force_highlight)
            if item:
                raw.append(item)

    extend(ir.get("lightReplies"), True)
    extend(ir.get("highLightReplies"), True)
    extend(ir.get("preReplies"), True)
    extend(ir.get("hotReplies"), True)
    extend(ir.get("topReplies"), True)
    extend(ir.get("recommendReplies"), False)
    extend(ir.get("initialReplies"), None)

    by_pid: dict[str, dict[str, Any]] = {}
    for item in raw:
        pid = item["pid"]
        old = by_pid.get(pid)
        if old is None or item["light_count"] > old["light_count"]:
            by_pid[pid] = item
        elif item["light_count"] == old["light_count"] and item["is_highlight"] and not old["is_highlight"]:
            by_pid[pid] = item

    merged = list(by_pid.values())
    merged.sort(key=lambda x: (-x["light_count"], -(x["sub_replies"] or 0)))
    return merged


def merge_thread_reply_lists(*lists: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """合并 voice / bbs 等多来源回复，同一 pid 保留亮数更高的条目。"""
    by_pid: dict[str, dict[str, Any]] = {}
    for lst in lists:
        for item in lst:
            pid = item.get("pid")
            if not pid:
                continue
            old = by_pid.get(pid)
            if old is None or item["light_count"] > old["light_count"]:
                by_pid[pid] = item
            elif item["light_count"] == old["light_count"] and item.get("is_highlight") and not old.get(
                "is_highlight"
            ):
                by_pid[pid] = item
    out = list(by_pid.values())
    out.sort(key=lambda x: (-x["light_count"], -(x["sub_replies"] or 0)))
    return out


def fetch_bbs_thread_page_props(session: requests.Session, tid: str) -> dict[str, Any] | None:
    """bbs 帖页与 voice 同源 Next.js，部分场景首屏回复条数多于 voice。"""
    url = f"{BBS_BASE}/{tid}.html"
    try:
        r = session.get(url, timeout=DEFAULT_TIMEOUT_SEC)
        r.raise_for_status()
        nxt = extract_next_data(r.text)
        return nxt.get("props", {}).get("pageProps") or None
    except Exception:
        return None


def fetch_bbs_502_hot_posts(
    session: requests.Session,
    *,
    limit: int = 10,
    url: str = BBS_NBA_NEWS_HOT_URL,
) -> list[dict[str, Any]]:
    """
    抓取篮球资讯版热帖列表页前 N 条（默认 https://bbs.hupu.com/502-hot ）。

    解析 PC 版 `li.bbs-sl-web-post-body` 结构；详情仍用 `fetch_news_detail`（voice）。
    """
    r = session.get(url, timeout=DEFAULT_TIMEOUT_SEC)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out: list[dict[str, Any]] = []

    for li in soup.select("li.bbs-sl-web-post-body"):
        a = li.select_one("a.p-title")
        if not a or not a.get("href"):
            continue
        m = _BBS_LIST_HREF_RE.match(a["href"].strip())
        if not m:
            continue
        tid = m.group(1)
        title = a.get_text(strip=True)
        datum_el = li.select_one(".post-datum")
        auth_el = li.select_one(".post-auth")
        time_el = li.select_one(".post-time")

        replies: int | None = None
        views: int | None = None
        if datum_el:
            raw = datum_el.get_text(strip=True).replace(",", "")
            parts = [p.strip() for p in raw.split("/") if p.strip()]
            if len(parts) >= 2:
                try:
                    replies = int(parts[0])
                    views = int(parts[1].replace(" ", ""))
                except ValueError:
                    pass

        out.append(
            {
                "nid": None,
                "title": title,
                "time_display": time_el.get_text(strip=True) if time_el else None,
                "origin": None,
                "cover_image": None,
                "replies": replies if replies is not None else 0,
                "views": views,
                "author_display": auth_el.get_text(strip=True) if auth_el else None,
                "source_url": f"{BBS_BASE}/{tid}.html",
                "tid": tid,
                "voice_list_url": f"{VOICE_BASE}/bbs/{tid}",
                "source_list_url": url,
            }
        )
        if len(out) >= limit:
            break

    return out


def fetch_nba_list_page(session: requests.Session, page: int = 1) -> dict[str, Any]:
    """One list page: raw items from pageProps.data plus nav metadata."""
    url = f"{VOICE_BASE}/nba/{page}"
    r = session.get(url, timeout=DEFAULT_TIMEOUT_SEC)
    r.raise_for_status()
    nxt = extract_next_data(r.text)
    props = nxt["props"]["pageProps"]
    return {
        "nav_type": props.get("navType"),
        "page": props.get("page", page),
        "total": props.get("total"),
        "items": props.get("data") or [],
    }


def fetch_news_detail(session: requests.Session, tid: str) -> dict[str, Any]:
    """Thread detail for /bbs/{tid}."""
    url = f"{VOICE_BASE}/bbs/{tid}"
    r = session.get(url, timeout=DEFAULT_TIMEOUT_SEC)
    r.raise_for_status()
    nxt = extract_next_data(r.text)
    pp = nxt["props"]["pageProps"]
    thread_data = pp.get("threadData") or {}
    inner = thread_data.get("data") or {}
    if not inner and thread_data.get("success") is False:
        raise ValueError(thread_data.get("message") or "threadData unavailable")

    t_detail = (pp.get("threadInfo") or {}).get("t_detail") or {}
    t_author = (pp.get("threadInfo") or {}).get("t_author") or {}
    user = t_detail.get("user") or t_author

    title = (t_detail.get("title") or "").strip()
    content_html = normalize_content_html((t_detail.get("content") or "").strip())
    author_name = (user or {}).get("username") or (user or {}).get("name")
    puid = (user or {}).get("puid")
    update_time = (t_detail.get("update") or "").strip() or None

    images: list[str] = []
    for img in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', content_html, re.I):
        images.append(img.group(1))

    thread_replies = extract_thread_replies(pp)
    bbs_pp = fetch_bbs_thread_page_props(session, str(pp.get("tid") or tid))
    if bbs_pp:
        time.sleep(min(1.0, REQUEST_DELAY_SEC))
        thread_replies = merge_thread_reply_lists(thread_replies, extract_thread_replies(bbs_pp))

    return {
        "tid": str(pp.get("tid") or tid),
        "title": title,
        "author": {"puid": str(puid) if puid is not None else None, "username": author_name},
        "published_display": update_time,
        "content_html": content_html,
        "images": images,
        "replies": t_detail.get("replies"),
        "hits": t_detail.get("hits"),
        "thread_replies": thread_replies,
        "raw_basic_info": (inner.get("basicInfo") if isinstance(inner, dict) else None),
    }


def fetch_nba_news_list(
    session: requests.Session,
    max_pages: int = 1,
    delay_sec: float = REQUEST_DELAY_SEC,
) -> list[dict[str, Any]]:
    """Fetch page 1..max_pages with delay between page requests."""
    merged: list[dict[str, Any]] = []
    for p in range(1, max_pages + 1):
        if p > 1:
            time.sleep(delay_sec)
        block = fetch_nba_list_page(session, p)
        for raw in block["items"]:
            tid = extract_tid_from_voice_url(raw.get("url"))
            merged.append(
                {
                    "nid": raw.get("nid"),
                    "title": raw.get("title"),
                    "time_display": raw.get("time"),
                    "origin": raw.get("origin"),
                    "cover_image": raw.get("img"),
                    "replies": raw.get("replies", 0),
                    "source_url": raw.get("url"),
                    "tid": tid,
                    "voice_list_url": f"{VOICE_BASE}/bbs/{tid}" if tid else None,
                }
            )
    return merged


def fetch_details_for_list(
    session: requests.Session,
    list_items: list[dict[str, Any]],
    *,
    limit: int | None = 20,
    delay_sec: float = REQUEST_DELAY_SEC,
) -> list[dict[str, Any]]:
    """Fetch detail for items that have tid, up to limit entries."""
    out: list[dict[str, Any]] = []
    count = 0
    for item in list_items:
        tid = item.get("tid")
        if not tid:
            continue
        if limit is not None and count >= limit:
            break
        if count > 0:
            time.sleep(delay_sec)
        detail = fetch_news_detail(session, tid)
        detail["list_meta"] = {
            "nid": item.get("nid"),
            "time_display": item.get("time_display"),
            "origin": item.get("origin"),
            "cover_image": item.get("cover_image"),
        }
        out.append(detail)
        count += 1
    return out
