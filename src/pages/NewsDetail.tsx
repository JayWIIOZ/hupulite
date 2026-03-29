import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchNewsDetail, type NewsDetail } from "../api/hupulite";
import { ThreadReplyCard } from "../components/ThreadReplyCard";

/** 服务端已按亮排序；展示前 N 条（含非高亮，只要在同一合并列表中） */
const REPLY_DISPLAY_LIMIT = 20;

export function NewsDetailPage() {
  const { tid } = useParams<{ tid: string }>();
  const [detail, setDetail] = useState<NewsDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const articleBodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!tid) {
      setErr("缺少帖 id");
      setLoading(false);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const d = await fetchNewsDetail(tid);
        if (!cancelled) setDetail(d);
      } catch (e) {
        if (!cancelled)
          setErr(e instanceof Error ? e.message : "加载失败");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [tid]);

  useEffect(() => {
    const root = articleBodyRef.current;
    if (!root || !detail) return;
    root.querySelectorAll("img").forEach((img) => {
      img.referrerPolicy = "no-referrer";
      const src = img.getAttribute("src");
      if (src?.startsWith("//")) img.setAttribute("src", `https:${src}`);
    });
  }, [detail]);

  const visibleReplies = useMemo(() => {
    const all = detail?.thread_replies ?? [];
    return all.slice(0, REPLY_DISPLAY_LIMIT);
  }, [detail]);

  const replyTotal = detail?.replies ?? null;

  return (
    <div className="page detail-page">
      <header className="page-header">
        <Link to="/" className="back">
          ← 返回列表
        </Link>
      </header>
      {loading && <p className="muted">加载正文…</p>}
      {err && <p className="banner banner-err">{err}</p>}
      {detail && (
        <>
          <article className="article">
            <h1 className="article-title">{detail.title}</h1>
            <p className="article-meta">
              {detail.author?.username ?? "—"}
              {detail.hits != null ? ` · ${detail.hits} 浏览` : ""}
              {detail.replies != null ? ` · ${detail.replies} 回复` : ""}
            </p>
            <div
              ref={articleBodyRef}
              className="article-body"
              dangerouslySetInnerHTML={{ __html: detail.content_html }}
            />
          </article>

          {visibleReplies.length > 0 ? (
            <section className="replies-section" aria-label="网友评论">
              <h2 className="replies-heading">
                热门评论（最多 {REPLY_DISPLAY_LIMIT} 条，按亮排序）
              </h2>
              <p className="muted replies-hint">
                数据来自 voice 与 bbs 帖页 SSR 合并去重；首屏条数以虎扑为准，至多展示 {REPLY_DISPLAY_LIMIT}{" "}
                条。
              </p>
              <ul className="reply-list">
                {visibleReplies.map((r) => (
                  <ThreadReplyCard
                    key={r.pid || `${r.username}-${r.time_display}`}
                    reply={r}
                  />
                ))}
              </ul>
            </section>
          ) : replyTotal != null && replyTotal > 0 ? (
            <section className="replies-section muted" aria-label="评论">
              <p className="replies-empty-hint">
                本帖有回复，但当前没有可用的 SSR 高亮数据。请重启或稍后再试；若刚升级版本，服务端会在下次请求时自动重新抓取详情以补齐评论。
              </p>
            </section>
          ) : null}
        </>
      )}
    </div>
  );
}
