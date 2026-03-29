import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchNewsList, type NewsListItem } from "../api/hupulite";

export function NewsListPage() {
  const [items, setItems] = useState<NewsListItem[]>([]);
  const [fetchedAt, setFetchedAt] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (isRefresh: boolean) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setErr(null);
    try {
      const data = await fetchNewsList();
      setItems(data.items);
      setFetchedAt(data.list_fetched_at);
      if (data.error) setErr(data.error);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "加载失败");
      setItems([]);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void load(false);
  }, [load]);

  return (
    <div className="page">
      <header className="page-header">
        <h1>篮球资讯 · 热帖</h1>
        <button
          type="button"
          className="btn"
          disabled={loading || refreshing}
          onClick={() => void load(true)}
        >
          {refreshing ? "刷新中…" : "刷新"}
        </button>
      </header>
      {fetchedAt && (
        <p className="meta">
          列表同步：{fetchedAt.replace("T", " ").slice(0, 19)} UTC
        </p>
      )}
      {err && <p className="banner banner-warn">同步提示：{err}</p>}
      {loading && <p className="muted">加载中…</p>}
      {!loading && items.length === 0 && (
        <p className="muted">暂无数据。请先启动后端 API（默认 8765 端口）。</p>
      )}
      <ul className="card-list">
        {items.map((row) => (
          <li key={row.tid}>
            <Link className="card" to={`/news/${row.tid}`}>
              <span className="card-title">{row.title}</span>
              <span className="card-meta">
                {row.author_display ?? "—"} · {row.time_display ?? "—"} ·{" "}
                {row.replies} 回复
                {row.views != null ? ` · ${row.views} 浏览` : ""}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
