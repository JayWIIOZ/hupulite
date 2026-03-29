import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchBoxscore, type BoxscoreResponse } from "../api/hupulite";

function DataTable({
  headers,
  rows,
}: {
  headers: string[];
  rows: { name: string; player_url: string | null; cells: string[] }[];
}) {
  if (!headers.length) return null;
  return (
    <div className="boxscore-table-wrap">
      <table className="boxscore-table">
        <thead>
          <tr>
            {headers.map((h, i) => (
              <th key={i}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={`${r.name}-${ri}`}>
              {r.cells.map((c, ci) => (
                <td key={ci}>
                  {ci === 0 && r.player_url ? (
                    <a href={r.player_url} target="_blank" rel="noreferrer">
                      {c}
                    </a>
                  ) : (
                    c
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function BoxscorePage() {
  const { gameId } = useParams<{ gameId: string }>();
  const [data, setData] = useState<BoxscoreResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!gameId || !/^\d+$/.test(gameId)) {
      setErr("无效比赛 id");
      setLoading(false);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const d = await fetchBoxscore(gameId);
        if (!cancelled) setData(d);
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
  }, [gameId]);

  return (
    <div className="page boxscore-page">
      <header className="page-header">
        <Link to="/scores" className="back">
          ← 返回比分
        </Link>
      </header>
      {loading && <p className="muted">加载数据统计…</p>}
      {err && <p className="banner banner-err">{err}</p>}
      {data && (
        <>
          <h1 className="boxscore-title">
            {data.page_title ?? `比赛 ${data.game_id}`}
          </h1>
          <p className="meta boxscore-meta">
            <a href={data.source_url} target="_blank" rel="noreferrer">
              虎扑原页
            </a>
            {data.fetched_at
              ? ` · 抓取 ${data.fetched_at.replace("T", " ").slice(0, 19)}`
              : ""}
          </p>
          {(data.meta.started_at || data.meta.arena || data.meta.duration) && (
            <ul className="boxscore-info">
              {data.meta.started_at && <li>开赛：{data.meta.started_at}</li>}
              {data.meta.duration && <li>耗时：{data.meta.duration}</li>}
              {data.meta.arena && <li>球馆：{data.meta.arena}</li>}
            </ul>
          )}

          {data.quarter_summary.rows.length > 0 && (
            <section className="boxscore-section">
              <h2 className="boxscore-section-title">各节比分</h2>
              <div className="boxscore-table-wrap">
                <table className="boxscore-table">
                  <tbody>
                    {data.quarter_summary.rows.map((row, ri) => (
                      <tr key={ri}>
                        {row.map((c, ci) => (
                          <td key={ci}>{c}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {data.teams.map((team) => (
            <section key={team.team_title} className="boxscore-section">
              <h2 className="boxscore-section-title">{team.team_title}</h2>
              <h3 className="boxscore-subtitle">首发</h3>
              <DataTable headers={team.headers} rows={team.starters} />
              {team.bench.length > 0 && (
                <>
                  <h3 className="boxscore-subtitle">替补</h3>
                  <DataTable headers={team.headers} rows={team.bench} />
                </>
              )}
              {team.team_totals && team.team_totals.length > 0 && (
                <p className="muted boxscore-totals">
                  {team.team_totals.join(" · ")}
                </p>
              )}
            </section>
          ))}
        </>
      )}
    </div>
  );
}
