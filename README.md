# ThinkFirst Lab

ThinkFirst Lab 是 Coding 101 2027 的 Python 除錯練習平台。第二階段提供四道除錯題、Monaco 編輯器、Docker 真實執行與提交、AST 候選、逐步變數追蹤及匿名學習歷程。右側三階導師與預測保留介面及受保護的 API，等下一階段接上提示狀態機。開發與驗收依 [PRD v1.0](docs/PRD.md) 與 [原始提案](docs/reference/README.md)。

## Windows 本機啟動

1. 由團隊私有 GitHub 倉庫下載 ZIP 並解壓縮，或取得團隊提供的完整原始碼。
2. 安裝並開啟 Docker Desktop，選擇 Linux 容器。等 Docker Desktop 顯示引擎已啟動。
3. 在專案資料夾的檔案總管地址列輸入 `powershell` 後按 Enter。執行以下指令。

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start-windows.ps1
```

腳本建立本機 `.env`、生成 runner 憑證、建置映像、等待服務健康並開啟預設瀏覽器。若下載的檔案被 Windows 標示來自網路，可改用已核對的私有 Git clone 執行。第一次建置需要網路和 Docker 儲存空間，建議預留 10 GB。若 3000 已有服務，將 `.env` 的 `THINKFIRST_WEB_PORT` 改成其他可用連接埠。關閉服務可在專案資料夾執行 `docker compose down`，學習紀錄資料卷會保留。

## Docker Compose 通用啟動

在專案根目錄複製 `.env.example` 為 `.env`，以密碼管理工具或 `openssl rand -hex 32` 生成獨立隨機值，填入 `THINKFIRST_RUNNER_TOKEN`。

```sh
docker compose config --quiet
docker compose build sandbox
docker compose up -d --build --wait
docker compose ps
```

瀏覽器開啟 `http://127.0.0.1:3000/`。如果 runner 啟動失敗，使用 `docker compose logs runner --tail 30`。預設要求 Linux cgroup v2 可實際限制資源。若 Docker 未能建立安全容器，網頁可顯示題目及編輯器，執行請求回報 503。單人受控 Cloud 驗收可顯式選擇 `process`，由 seccomp 及 Linux 硬限制啟動隔離容器。參照 [隔離模式](runner/README.md)。

## 原生開發

需要 Node.js 24 LTS（亦支援 22.13 以上的 22 系列）、uv、Python 3.11 與 Docker Linux daemon。先將 `.env.example` 複製為 `.env`，填入同一個隨機 runner 憑證，在開發機上使用範例 loopback 位址。

```sh
uv python install 3.11
uv sync --project backend --locked
npm --prefix frontend ci
docker compose build sandbox
```

從專案根目錄開三個終端機，各執行一項。下列 runner 指令從專案的 `.env` 載入設定，只傳給本機 broker。

```sh
uv run --project backend --locked --env-file .env python -m runner.broker
```

```sh
uv run --directory backend --locked uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```sh
npm --prefix frontend run dev
```

本次 Cloud 的 uv 與 npm 快取需位於可寫目錄。既有快取路徑為 `/workspace/work/uv-cache`、`/workspace/work/uv-python`、`/workspace/work/npm-cache`，對應 `UV_CACHE_DIR`、`UV_PYTHON_INSTALL_DIR`、`npm_config_cache`。正式部署可將 `VITE_API_BASE_URL` 設為 HTTPS API 網域，並在 API 的 `THINKFIRST_CORS_ORIGINS` 填前端的完整來源。Compose 使用同源代理。只在後端設定內部 runner 或後續模型憑證。

## 練習操作

- 從題庫開啟一題。題意、函式合約與公開測資在左側，Python 編輯器在中間。
- 點 **執行** 會跑公開測資。結果顯示實際回傳、預期值、標準輸出、錯誤行與耗時。AST 面板可定位候選行。
- 在 **變數追蹤** 選公開測資，再點執行。可逐步看變數、條件真偽、迴圈及函式深度。追蹤有步數與大小上限。
- 點 **提交** 會加入隱藏測資，畫面顯示合計通過數。通過後可另開練習。重設只還原編輯器，匿名歷程可從上方導覽開啟。
- 題目採 Python 教學函式，使用函式回傳值比對預期結果。可使用常見內建函式、控制流程與資料結構。隔離器限制模組匯入與系統 I/O。

## 測試

```sh
uv run --directory backend --locked ruff check app ../runner ../tests
uv run --directory backend --locked pytest
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
```

真實 Docker 驗收以 `THINKFIRST_TEST_DOCKER=1 uv run --directory backend --locked pytest -s` 啟用。已有本機 process 版驗收環境時，可額外設定 `THINKFIRST_TEST_RUNNER_PROFILE=process`。瀏覽器測試使用編譯後網站與真實 API。開發環境可用 `npm --prefix frontend run test:e2e` 啟動測試服務。驗收已啟動的 Compose 網站可設定 `THINKFIRST_E2E_BASE_URL=http://127.0.0.1:3000` 與 `THINKFIRST_E2E_REAL=1`，再執行同一指令。需先在 `frontend/` 執行 `npx playwright install chromium`，或以 `THINKFIRST_CHROMIUM` 指定相容的 Chromium。

## 專案與交付文件

| 目錄 | 用途 |
| --- | --- |
| `frontend/` | React、TypeScript、Vite、Monaco 與 Playwright |
| `backend/app/` | FastAPI、公開題庫、權限、SQLite、執行合約及 AST |
| `runner/` | 私有 broker、Docker 資源控制與容器內 Python 追蹤 |
| `problems/` | 公開題意，另有供伺服器及團隊使用的隱藏案例與參考解 |
| `tests/` | pytest API、AST 與真實隔離驗收 |
| `scripts/` | Windows 啟動 |
| `docs/` | PRD、架構、證據、協作紀錄與部署計畫 |

- Git 來源與 `problems/private/` 僅供團隊私有倉庫。完整源碼可用 `git archive --format=zip --prefix=thinkfirst-lab/ -o thinkfirst-lab.zip HEAD` 匯出。原 PPT 含姓名，保留在工作區並排除於 Git 發布。SQLite、私密憑證、依賴目錄與暫存環境均由本機重建。
- 第二階段內容、差異及人工驗收見 [開發報告](docs/phase-2.md)。
- 逐項結果及實際畫面見 [測試報告](docs/phase-2-tests.md)。
- Vercel 與 Compose 部署、費用及維護見 [部署規劃](docs/deployment.md)。
- 任務與人工審查見 [階段待辦](docs/phase-2-review.md) 與 [AI 協作紀錄](docs/ai-log.md)。
