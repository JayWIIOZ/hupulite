import { isPermissionGranted, requestPermission, sendNotification } from "@tauri-apps/plugin-notification";
import { isTauri } from "@tauri-apps/api/core";
import { useCallback, useEffect, useRef, useState } from "react";
import { ScoreCard } from "../components/ScoreCard";
import { fetchScores, type ScoreGame, type ScoresResponse } from "../api/hupulite";

const POLL_MS = 25_000;
const NOTIFY_DEBOUNCE_MS = 12_000;

function gamesSignature(games: ScoreGame[]): string {
  return JSON.stringify(
    games.map((g) => ({
      id: g.game_id,
      s1: g.score_1,
      s2: g.score_2,
      st: g.status,
      lp: g.live_period,
      lc: g.live_clock,
    })),
  );
}

function hasProbableLiveGame(games: ScoreGame[]): boolean {
  return games.some((g) => {
    const s = g.status ?? "";
    if (s.includes("已结束")) return false;
    if (s.includes("未开始") || s.includes("延期")) return false;
    return true;
  });
}

function formatLiveSummary(games: ScoreGame[]): string {
  return games
    .filter((g) => {
      const s = g.status ?? "";
      return s && !s.includes("已结束");
    })
    .slice(0, 4)
    .map((g) => {
      const live = [g.live_period, g.live_clock].filter(Boolean).join(" ");
      const tail = live ? `${g.status} ${live}` : (g.status ?? "");
      return `${g.team_1 ?? "?"} ${g.score_1 ?? "-"} : ${g.score_2 ?? "-"} ${g.team_2 ?? "?"}（${tail}）`;
    })
    .join("\n");
}

export function ScoresPage() {
  const [data, setData] = useState<ScoresResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const prevSig = useRef<string | null>(null);
  const lastNotifyAt = useRef(0);

  const poll = useCallback(async () => {
    setErr(null);
    try {
      const next = await fetchScores();
      setData(next);
      if (next.error) setErr(next.error);

      const sig = gamesSignature(next.games);
      if (
        isTauri() &&
        prevSig.current !== null &&
        sig !== prevSig.current &&
        hasProbableLiveGame(next.games)
      ) {
        const now = Date.now();
        if (now - lastNotifyAt.current >= NOTIFY_DEBOUNCE_MS) {
          lastNotifyAt.current = now;
          const granted = await isPermissionGranted();
          if (!granted) {
            const p = await requestPermission();
            if (p !== "granted") return;
          }
          const body = formatLiveSummary(next.games);
          await sendNotification({
            title: "HupuLite · 比分更新",
            body: body || "比赛状态有变化",
          });
        }
      }
      prevSig.current = sig;
    } catch (e) {
      setErr(e instanceof Error ? e.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void poll();
    const id = window.setInterval(() => void poll(), POLL_MS);
    return () => window.clearInterval(id);
  }, [poll]);

  return (
    <div className="page">
      <header className="page-header">
        <h1>今日比分</h1>
        <button type="button" className="btn" onClick={() => void poll()}>
          立即刷新
        </button>
      </header>
      {data && (
        <p className="meta">
          赛程日 {data.date}
          {data.fetched_at
            ? ` · 抓取 ${data.fetched_at.replace("T", " ").slice(0, 19)}`
            : ""}
        </p>
      )}
      {err && <p className="banner banner-warn">{err}</p>}
      {loading && !data && <p className="muted">加载中…</p>}
      <ul className="score-list">
        {(data?.games ?? []).map((g, i) => (
          <ScoreCard key={`${g.game_id ?? i}-${i}`} game={g} />
        ))}
      </ul>
      {!loading && (data?.games.length ?? 0) === 0 && (
        <p className="muted">当日无赛程或尚未同步。</p>
      )}
    </div>
  );
}
