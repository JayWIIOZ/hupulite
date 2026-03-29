import { Link } from "react-router-dom";
import type { ScoreGame } from "../api/hupulite";

type Props = {
  game: ScoreGame;
};

function normalizeImgUrl(url: string | null | undefined): string | null {
  const u = url?.trim();
  if (!u) return null;
  if (u.startsWith("//")) return `https:${u}`;
  return u;
}

/** 比分页队标：优先虎扑 CDN（与 nba 赛程页一致），避免 WebView 下第三方 SVG 组件不渲染 */
function TeamLogoImg({
  src,
  label,
}: {
  src: string | null | undefined;
  label: string | null | undefined;
}) {
  const url = normalizeImgUrl(src);
  if (!url) {
    return (
      <span
        className="team-logo-fallback"
        aria-hidden
        title={label ?? undefined}
      />
    );
  }
  return (
    <img
      className="team-logo"
      src={url}
      alt=""
      width={36}
      height={36}
      loading="lazy"
      decoding="async"
      referrerPolicy="no-referrer"
      title={label ?? undefined}
    />
  );
}

export function ScoreCard({ game }: Props) {
  const body = (
    <>
      <div className="score-teams">
        <div className="score-side">
          <TeamLogoImg src={game.team_1_logo} label={game.team_1} />
          <span className="team-name">{game.team_1 ?? "—"}</span>
        </div>
        <span className="score-num">
          {game.score_1 ?? "-"} : {game.score_2 ?? "-"}
        </span>
        <div className="score-side score-side-right">
          <TeamLogoImg src={game.team_2_logo} label={game.team_2} />
          <span className="team-name">{game.team_2 ?? "—"}</span>
        </div>
      </div>
      <div className="score-status-row">
        <span className="score-status">{game.status ?? "—"}</span>
      </div>
      {game.game_id && (
        <span className="score-detail-hint">点击查看数据统计 →</span>
      )}
    </>
  );

  return (
    <li className="score-card">
      {game.game_id ? (
        <Link to={`/scores/box/${game.game_id}`} className="score-card-link">
          {body}
        </Link>
      ) : (
        body
      )}
    </li>
  );
}
