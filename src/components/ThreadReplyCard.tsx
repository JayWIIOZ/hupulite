import { useEffect, useRef } from "react";
import type { ThreadReply } from "../api/hupulite";

type Props = {
  reply: ThreadReply;
};

export function ThreadReplyCard({ reply }: Props) {
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = bodyRef.current;
    if (!root) return;
    root.querySelectorAll("img").forEach((img) => {
      img.referrerPolicy = "no-referrer";
      const src = img.getAttribute("src");
      if (src?.startsWith("//")) img.setAttribute("src", `https:${src}`);
    });
  }, [reply.content_html]);

  const name = reply.username?.trim() || "JR";

  return (
    <li className="reply-card">
      <div className="reply-head">
        {reply.avatar ? (
          <img
            className="reply-avatar"
            src={
              reply.avatar.startsWith("//")
                ? `https:${reply.avatar}`
                : reply.avatar
            }
            alt=""
            loading="lazy"
            referrerPolicy="no-referrer"
          />
        ) : (
          <span className="reply-avatar-fallback" aria-hidden />
        )}
        <div className="reply-who">
          <span className="reply-user">{name}</span>
          <span className="reply-meta">
            <span className="reply-lights">{reply.light_count} 亮</span>
            {reply.sub_replies > 0 ? ` · ${reply.sub_replies} 条回复` : ""}
            {reply.time_display ? ` · ${reply.time_display}` : ""}
          </span>
        </div>
      </div>
      <div
        ref={bodyRef}
        className="reply-body"
        dangerouslySetInnerHTML={{ __html: reply.content_html }}
      />
    </li>
  );
}
