# HupuLite 数据 schema（Phase 1）

统一 JSON 字段约定，供 Phase 2 SQLite / API 映射使用。时间以 **UTC ISO8601** 为佳；当前爬虫从页面拿到的多为**展示用字符串**（如「1小时前」），后续可在服务层解析或存原样。

## 1. 新闻列表项 `news_list.json`

列表数据源：**篮球资讯版热帖** [`https://bbs.hupu.com/502-hot`](https://bbs.hupu.com/502-hot)（PC HTML，前 10 条）。

| 字段 | 类型 | 说明 |
|------|------|------|
| `nid` | int \| null | voice 列表节点 id；本数据源为 null |
| `title` | string | 标题 |
| `time_display` | string \| null | 列表时间（如 `03-28 09:34`） |
| `origin` | string \| null | 来源；本页多为 null |
| `cover_image` | string \| null | 封面；本页列表无图时为 null |
| `replies` | int | 回复数（自 `.post-datum` 解析） |
| `views` | int \| null | 浏览量（`回复 / 浏览` 后半段） |
| `author_display` | string \| null | 列表展示作者名 |
| `source_url` | string | 帖链 `https://bbs.hupu.com/{tid}.html` |
| `tid` | string | 论坛帖 id |
| `voice_list_url` | string | 语音站详情 `https://voice.hupu.com/bbs/{tid}`（供 `fetch_news_detail`） |
| `source_list_url` | string | 列表页 URL（502-hot） |

（历史：亦曾使用 `voice.hupu.com/nba` 的 `__NEXT_DATA__`；函数 `fetch_nba_news_list` 仍保留作备用。）

## 2. 新闻详情 `news_detail_{tid}.json`

| 字段 | 类型 | 说明 |
|------|------|------|
| `tid` | string | 帖 id |
| `title` | string | 含标签前缀如 `[流言板]` |
| `author` | object | `puid`, `username` |
| `published_display` | string \| null | 详情里的 `update` 字段，常为空 |
| `content_html` | string | 正文 HTML（含 `<img>` 等） |
| `images` | string[] | 从正文 HTML 抽出的图片 URL |
| `replies` | int \| null | 回复数 |
| `hits` | int \| null | 浏览量 |
| `thread_replies` | array | 帖下评论：`initialRepliesData` 多类列表（如 `lightReplies` / `initialReplies` / `hotReplies` 等）合并去重；并额外请求 **bbs 同帖** `__NEXT_DATA__` 再合并；按 **亮数降序** |
| `raw_basic_info` | object \| null | 原始 `basicInfo`，便于扩展 |
| `list_meta` | object \| null | 跑 `run_phase1` 时附带列表侧 nid/封面等 |

`thread_replies[]` 元素（API 与爬虫一致）：`pid`, `username`, `avatar`, `content_html`, `light_count`, `sub_replies`, `time_display`, `is_highlight`。

## 3. 比分快照 `scores.json`

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | string | 赛程日 `YYYY-MM-DD`（与 URL 一致） |
| `source_url` | string | 抓取的页面 URL |
| `fetched_at` | string | UTC ISO8601 抓取时间 |
| `games` | array | 当日解析到的比赛卡片 |

### `games[]` 元素

| 字段 | 类型 | 说明 |
|------|------|------|
| `game_id` | string \| null | 虎扑比赛 id（来自 `/games/boxscore/{id}`） |
| `team_1` | string \| null | 第一支队伍简称（页面左/上侧） |
| `team_2` | string \| null | 第二支 |
| `score_1` | int \| null | 第一队得分；未赛可能无数字节点 |
| `score_2` | int \| null | 第二队得分 |
| `status` | string \| null | 如 `已结束`、进行中描述等（`team_vs_b` 合并文案） |
| `live_period` | string \| null | 进行中：如 `第3节`、`加时`（从状态区解析） |
| `live_clock` | string \| null | 进行中：剩余时间如 `05:32` |
| `team_1_logo` / `team_2_logo` | string \| null | 队标 URL（页面 `.img img[src]`，`//` 已规范为 `https:`） |
| `team_1_slug` / `team_2_slug` | string \| null | 球队页 slug（`/teams/{slug}`） |

**注意**：`team_1` / `team_2` 与主客场对应关系以虎扑 HTML 为准，命名仅表达解析顺序。

## 4. 数据源与限制

| 能力 | URL / 方式 |
|------|------------|
| NBA 资讯热帖列表 | `GET https://bbs.hupu.com/502-hot` → `li.bbs-sl-web-post-body` + `a.p-title` |
| NBA 新闻列表（备用） | `GET https://voice.hupu.com/nba/{page}` → `__NEXT_DATA__.props.pageProps.data` |
| 新闻详情 | `GET https://voice.hupu.com/bbs/{tid}` → `threadInfo.t_detail` |
| 比分 | `GET https://nba.hupu.com/games/{YYYY-MM-DD}` → `div.team_vs` 等 DOM |
| 单场数据统计 | `GET https://nba.hupu.com/games/boxscore/{game_id}` → 各节比分表 + 球员数据表 |

比分 **未** 使用 WebSocket；为 PC 静态页解析。若日后接入 App 专用接口，可新增 `scores_live.json` 或扩展本结构中的 `source` 字段，而不破坏现有字段。

## 5. Phase 2 SQLite（已实现）

数据库路径默认：`backend/data/app.db`（可用环境变量 `HUPLITE_DB_PATH` 覆盖）。

| 表 | 说明 |
|----|------|
| `news_list_item` | 502-hot 列表行：`tid` PK，`sort_order`，`list_fetched_at` |
| `news_detail` | 详情：`tid` PK，`author_json` / `images_json` / **`replies_json`**（评论列表 JSON），`detail_fetched_at` |
| `score_game` | 某日赛程：`game_date` + 行数据，含队标与 slug 列；**同步时 merge**：当日已全部「已结束」则不再请求远端；**换日**时删除 `game_date` 早于当日的行 |
| `cache_meta` | `news_list_fetched_at`、`news_list_error`、`scores_error` 等 |

## 6. Phase 2 REST API

本地默认 `http://127.0.0.1:8765`（`HUPLITE_API_PORT` 可改）。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 存活检查 |
| GET | `/news` | 缓存的列表 + `list_fetched_at`、`error` |
| GET | `/news/{tid}` | 详情；缓存未命中或超过 `HUPLITE_DETAIL_MAX_AGE_MINUTES`（默认 15）则拉取 voice；若行内 **`replies_json` 为空但 `replies>0`**（或升级后列为 NULL），**即使仍在新鲜窗口内也会重新抓取**，避免评论区长期空白 |
| GET | `/scores` | 当日比分；`?date=YYYY-MM-DD` 可选 |
| GET | `/scores?date=YYYY-MM-DD` | 指定比赛日 |
| GET | `/scores/boxscore/{game_id}` | 实时拉取该场比赛虎扑数据统计页 JSON（无 SQLite 缓存） |

CORS：仅允许 `http://localhost:*` 与 `http://127.0.0.1:*`（正则）。

**定时任务**（进程内 APScheduler）：新闻列表每 **15 分钟**；比分每 **60 秒** + 随机 **jitter**（默认 8 秒）。环境变量：`HUPLITE_NEWS_REFRESH_MINUTES`、`HUPLITE_SCORES_REFRESH_SECONDS`、`HUPLITE_SCORES_JITTER`。

**启动**（在 `backend/` 下）：

```bash
.venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8765
```

## 7. Phase 3 桌面端（Tauri）

- 产品名 **HupuLite**，窗口约 `980×720`，导航：**资讯**（502 热帖列表 + 详情）、**比分**（约 25s 轮询本地 API；**比分卡可进数据统计页** `/scores/box/{game_id}`）。
- 前端默认请求 `http://127.0.0.1:8765`，可通过构建环境变量 `VITE_API_BASE_URL` 修改。
- **托盘**：关闭窗口时隐藏进程；托盘菜单「显示主窗口」「退出」；双击托盘图标显示窗口。
- **系统通知**：在「比分」页检测到进行中比赛比分/状态变化时，在已授权前提下推送（约 12s 去抖）。
- **开发**：终端 1 启动上述 FastAPI；终端 2 在项目根目录执行 `npm run tauri dev`。
