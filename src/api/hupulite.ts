import { API_BASE_URL } from "../config";

export type NewsListItem = {
  tid: string;
  sort_order: number;
  title: string;
  time_display: string | null;
  author_display: string | null;
  replies: number;
  views: number | null;
  source_url: string;
  voice_list_url: string;
  source_list_url: string;
  list_fetched_at: string;
};

export type NewsListResponse = {
  items: NewsListItem[];
  list_fetched_at: string | null;
  error: string | null;
};

export type ThreadReply = {
  pid: string;
  username: string | null;
  avatar: string | null;
  content_html: string;
  light_count: number;
  sub_replies: number;
  time_display: string | null;
  is_highlight: boolean;
};

export type NewsDetail = {
  tid: string;
  title: string;
  author: { puid: string | null; username: string | null };
  published_display: string | null;
  content_html: string;
  images: string[];
  replies: number | null;
  hits: number | null;
  thread_replies: ThreadReply[];
  detail_fetched_at: string;
};

export type ScoreGame = {
  game_id: string | null;
  team_1: string | null;
  team_2: string | null;
  team_1_logo: string | null;
  team_2_logo: string | null;
  team_1_slug: string | null;
  team_2_slug: string | null;
  score_1: number | null;
  score_2: number | null;
  status: string | null;
  /** 进行中：如「第3节」 */
  live_period: string | null;
  /** 进行中：如「05:32」 */
  live_clock: string | null;
};

export type BoxscorePlayerRow = {
  name: string;
  player_url: string | null;
  cells: string[];
};

export type BoxscoreTeamBlock = {
  team_title: string;
  headers: string[];
  starters: BoxscorePlayerRow[];
  bench: BoxscorePlayerRow[];
  team_totals: string[] | null;
};

export type BoxscoreResponse = {
  game_id: string;
  source_url: string;
  fetched_at: string;
  page_title: string | null;
  meta: {
    arena: string | null;
    duration: string | null;
    started_at: string | null;
  };
  quarter_summary: { rows: string[][] };
  teams: BoxscoreTeamBlock[];
};

export type ScoresResponse = {
  date: string;
  source_url: string;
  fetched_at: string | null;
  games: ScoreGame[];
  error: string | null;
};

async function parseJson<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `${r.status} ${r.statusText}`);
  }
  return r.json() as Promise<T>;
}

export async function fetchNewsList(): Promise<NewsListResponse> {
  const r = await fetch(`${API_BASE_URL}/news`);
  return parseJson<NewsListResponse>(r);
}

export async function fetchNewsDetail(tid: string): Promise<NewsDetail> {
  const r = await fetch(`${API_BASE_URL}/news/${encodeURIComponent(tid)}`);
  const d = await parseJson<NewsDetail>(r);
  return { ...d, thread_replies: d.thread_replies ?? [] };
}

export async function fetchScores(date?: string): Promise<ScoresResponse> {
  const q = date ? `?date=${encodeURIComponent(date)}` : "";
  const r = await fetch(`${API_BASE_URL}/scores${q}`);
  const d = await parseJson<ScoresResponse>(r);
  return {
    ...d,
    games: d.games.map((g) => ({
      ...g,
      live_period: g.live_period ?? null,
      live_clock: g.live_clock ?? null,
    })),
  };
}

export async function fetchBoxscore(gameId: string): Promise<BoxscoreResponse> {
  const r = await fetch(
    `${API_BASE_URL}/scores/boxscore/${encodeURIComponent(gameId)}`,
  );
  return parseJson<BoxscoreResponse>(r);
}
