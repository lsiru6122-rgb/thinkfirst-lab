# ThinkFirst Lab

ThinkFirst Lab 是 Coding 101 2027 的 Python 除錯學習平台。第一階段提供繁體中文題庫、Monaco 編輯器，以及練習室、學習歷程與教師診斷的介面骨架。題庫讀取 FastAPI 的公開題型資料，二分搜尋頁使用提案中的公開範例。執行、提交、提示、預測、計分與班級統計列於後續開發。

開發與驗收依 [PRD v1.0](docs/PRD.md)。第一階段的環境實測、風險和驗收結果見 [第一階段交付](docs/phase-1.md)。

## 環境

- Node.js 24 LTS（亦支援 Node.js 22.13 以上的 22 系列）及 npm。
- Python 3.11 及 uv。uv 可替專案安裝相容的 Python。
- Docker Engine 與 Compose v2 用於容器啟動。原生開發可直接使用 npm 與 uv。

## 啟動

在本次 Cloud 工作區重跑指令時，先在每個相關終端機設定可寫的快取路徑。

```sh
export npm_config_cache=/workspace/work/npm-cache
export UV_CACHE_DIR=/workspace/work/uv-cache
export UV_PYTHON_INSTALL_DIR=/workspace/work/uv-python
```

從專案根目錄安裝鎖定的依賴。

```sh
cp .env.example .env
uv python install 3.11
uv sync --project backend --locked
npm --prefix frontend ci
```

開兩個終端機，各從專案根目錄執行一條。

```sh
uv run --directory backend --locked uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```sh
npm --prefix frontend run dev
```

從執行環境的瀏覽器開啟 `http://127.0.0.1:3000/`。可在 `.env` 調整前端連接埠 `THINKFIRST_WEB_PORT` 與 Vite API 代理 `THINKFIRST_API_TARGET`。調整後端連接埠時，Uvicorn 和代理目標須一致。階段一可用 API 為 `GET /health` 與 `GET /api/problems`。

Docker Compose 也有網頁與 API 設定，預設在主機的 loopback 發布網頁。

```sh
docker compose config --quiet
docker compose up --build -d
curl --fail http://127.0.0.1:3000/health
docker compose down
```

驗收同時啟動兩種模式時，Compose 可用 `THINKFIRST_WEB_PORT=3001 docker compose up --build -d`。Docker 的資源控制能力另行驗收後，才可啟用學生程式 runner。參見 [隔離執行器](runner/README.md)。

## 驗證

```sh
uv run --directory backend --locked ruff check app ../tests
uv run --directory backend --locked pytest
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
```

瀏覽器測試使用編譯後的網站與實際 API。Playwright 會開本機測試埠 `4173` 與 `8011`。

```sh
cd frontend
npx playwright install chromium
npm run test:e2e
```

若使用相容的系統 Chromium，可指定 `THINKFIRST_CHROMIUM=/usr/bin/chromium npm run test:e2e`。人工驗收可依序開啟 `/`、`/problems`、`/practice/binary-search`、`/history` 與 `/teacher`。編輯二分搜尋範例後可取消或確認重設。在窄螢幕可用方向鍵切換題目、編輯器與導師面板。

## 目錄

| 目錄 | 用途 |
| --- | --- |
| `frontend/` | React 18、TypeScript、Vite、Monaco、瀏覽器測試 |
| `backend/app/` | FastAPI 路由及錯誤合約。AST 與防洩題模組的預留位置在 `ast_guard/` |
| `problems/` | 公開題型清單。正式題目及伺服器專用資料將分開擴充 |
| `runner/` | 未來獨立的隔離執行器 |
| `tests/` | Python API 測試。前端測試位於 `frontend/src/` 與 `frontend/tests/e2e/` |
| `docs/` | 規格、原始提案位置、風險、架構決策、協作及驗收 |
| `.github/workflows/` | PR 與 main 的 CI 定義 |

- 三人分工、後續任務與 T01–T18 的驗收條件見 [開發待辦](docs/backlog.md)。
- 同源代理、資料界線及核心功能接入條件見 [架構決策](docs/adr/0001-foundation.md)。
- 第一階段 AI 協作與待人工審查見 [協作紀錄](docs/ai-log.md)。
