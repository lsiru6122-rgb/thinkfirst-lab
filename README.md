# ThinkFirst Lab

ThinkFirst Lab 是 Coding 101 2027 的 Python 除錯練習平台。四道題目提供 Monaco 編輯、Docker 執行、AST 候選與逐步變數追蹤。完成各階輸出預測可解鎖下一階提示，提交通過後可查看 Think-First 思考指數。開發與驗收依 [PRD v1.0](docs/PRD.md) 與 [原始提案](docs/reference/README.md)。

## Windows 本機啟動

1. 開啟原本的 `thinkfirst-lab` 專案資料夾。首次安裝可從私人 GitHub 倉庫複製專案。
2. 安裝並開啟 Docker Desktop，等待 Linux 容器引擎啟動。
3. 雙擊 `Start_ThinkFirst_Lab.cmd`。第一次會建立本機設定和憑證，建置完成後會開啟瀏覽器。也可在自己的 Chrome 或 Edge 輸入 `http://127.0.0.1:3000/`。
4. 雙擊 `Stop_ThinkFirst_Lab.cmd` 停止，再雙擊啟動檔即可重啟網站。使用相同網址和瀏覽器設定檔，可查詢該匿名身分的學習歷程。

安裝、`.env` 設定、可信腳本解除封鎖及舊資料保留步驟見 [Windows 安裝與操作](docs/windows-local.md)。

已安裝的 Windows 專案在原目錄完成一次 Git 關聯，接著雙擊 `Update_ThinkFirst_Lab.cmd` 進行備份、增量更新、重建及健康檢查。Release ZIP 為階段備份。 [一次性 Git 設定、更新及回退](docs/windows-update.md)

## Docker Compose 通用啟動

在專案根目錄複製 `.env.example` 為 `.env`，以密碼管理工具或 `openssl rand -hex 32` 生成獨立隨機值，填入 `THINKFIRST_RUNNER_TOKEN`。

```sh
docker compose config --quiet
docker compose build sandbox
docker compose up -d --build --wait
docker compose ps
```

瀏覽器開啟 `http://127.0.0.1:3000/`。Compose 自動配置私人 Redis，無 AI 金鑰也可使用規則備援。可用 `docker compose exec -T redis redis-cli ping` 檢查鎖階服務。如果 runner 啟動失敗，使用 `docker compose logs runner --tail 30`。預設要求 Linux cgroup v2 可實際限制資源。若 Docker 未能建立安全容器，網頁可顯示題目及編輯器，執行請求回報 503。單人受控 Cloud 驗收可顯式選擇 `process`，由 seccomp 及 Linux 硬限制啟動隔離容器。 [隔離模式](runner/README.md)

## 原生開發

需要 Node.js 24 LTS（亦支援 22.13 以上的 22 系列）、uv、Python 3.11 與 Docker Linux daemon。先將 `.env.example` 複製為 `.env`，填入同一個隨機 runner 憑證，在開發機上使用範例 loopback 位址。

```sh
uv python install 3.11
uv sync --project backend --locked
npm --prefix frontend ci
docker compose build sandbox
```

從專案根目錄開三個終端機，各執行一項。下列 runner 指令從專案的 `.env` 載入設定，只傳給本機 broker。

原生 API 要驗收提示時，先啟動獨立開發用 Redis，並在 `.env` 填入 `THINKFIRST_REDIS_URL=redis://127.0.0.1:6383/0`。使用整套 Compose 時由 Compose 自動設定。

```sh
docker run --detach --rm --name thinkfirst-dev-redis --publish 127.0.0.1:6383:6379 redis:7.2-alpine redis-server --save '' --appendonly no
```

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

## 資料庫初始化

API 第一次啟動會從同一份 `backend/app/services/schema.sql` 建立資料庫表、索引和外鍵設定。原生開發也可在專案根目錄手動初始化。

```sh
uv run --directory backend --locked python -m app.init_db
```

初始化可重複執行，會沿用已有的 SQLite 表及資料。Compose 使用 `learning` 資料卷，原生啟動預設使用 `.data/`。源碼 ZIP 只附表結構和初始化程式。 [交付清單](docs/stage2-handoff.md)

## 練習操作

- 從題庫開啟一題。題意、函式合約與公開測資在左側，Python 編輯器在中間。
- 點 **執行** 會跑公開測資。結果顯示實際回傳、預期值、標準輸出、錯誤行與耗時。AST 面板可定位候選行。
- 在 **變數追蹤** 選公開測資，再點執行。可逐步看變數、條件真偽、迴圈及函式深度。追蹤有步數與大小上限。
- 執行後在右欄索取提示，填入整數、整數列表、`null` 或「錯誤」。答對後按 **下一階**。錯誤預測須等候 15 秒才可再驗證。
- 點 **提交** 會加入隱藏測資。通過後鎖定思考指數，顯示提示權重、有效修改與首次預測正確率。重設只還原編輯器，匿名歷程可從上方導覽開啟。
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

真實 Docker 驗收以 `THINKFIRST_TEST_DOCKER=1 uv run --directory backend --locked pytest -s` 啟用。已有本機 process 版驗收環境時，可額外設定 `THINKFIRST_TEST_RUNNER_PROFILE=process`。Redis 整合測試用 `THINKFIRST_TEST_REDIS_URL` 指向獨立測試用 Redis。瀏覽器測試使用編譯後網站與真實 API。驗收已啟動的 Compose 網站時，設定 `THINKFIRST_E2E_BASE_URL=http://127.0.0.1:3000`、`THINKFIRST_E2E_REAL=1` 與 `THINKFIRST_E2E_TUTOR=1`，執行 `npm --prefix frontend run test:e2e`。需先在 `frontend/` 執行 `npx playwright install chromium`，或以 `THINKFIRST_CHROMIUM` 指定相容的 Chromium。

## 專案與交付文件

| 目錄 | 用途 |
| --- | --- |
| `frontend/` | React、TypeScript、Vite、Monaco 與 Playwright |
| `backend/app/` | FastAPI、公開題庫、權限、SQLite、執行合約及 AST |
| `runner/` | 私有 broker、Docker 資源控制與容器內 Python 追蹤 |
| `problems/` | 公開題意，另有供伺服器及團隊使用的隱藏案例與參考解 |
| `tests/` | pytest API、AST 與真實隔離驗收 |
| `scripts/` | Windows 啟動、停止及安全更新 |
| `docs/` | PRD、架構、證據、協作紀錄與部署計畫 |

- Git 來源與 `problems/private/` 僅供團隊私有倉庫。完整源碼可用 `git archive --format=zip --prefix=thinkfirst-lab/ -o thinkfirst-lab.zip HEAD` 匯出。原 PPT 含姓名，保留在工作區並排除於 Git 發布。SQLite、私密憑證、依賴目錄與暫存環境由本機管理，更新時保留現有的資料卷和本機設定。
- 第二階段內容、差異及人工驗收見 [開發報告](docs/phase-2.md)。
- 逐項結果及實際畫面見 [測試報告](docs/phase-2-tests.md)。
- 匿名歷程重啟修復、Windows 更新與回歸結果見 [Stage 2.1 修復報告](docs/stage2.1.md)。
- Stage 2、Stage 2.1 與基準 `main` 的差異見 [Stage 3 開發前核查](docs/stage3-audit.md)。
- 提示、鎖階、計分與 Windows 驗收見 [Stage 3 開發及驗收](docs/stage3.md)。
- 教師端的班級、匿名統計、CSV、供應商驗證及 Windows 試跑見 [Stage 4 教師端及驗收](docs/stage4.md)。
- Windows 3000 原地升級與回退見 [Stage 4 交付手冊](docs/stage4-release.md)。
- 匿名歷程分頁、乾淨安裝驗證與競賽證據見 [Stage 5 開發報告](docs/stage5.md)。
- Vercel 與 Compose 部署、費用及維護見 [部署規劃](docs/deployment.md)。
- 任務與人工審查見 [階段待辦](docs/phase-2-review.md) 與 [AI 協作紀錄](docs/ai-log.md)。

- Git 歷史還原、私人倉庫推送與三人協作見 [GitHub 私人倉庫](docs/github-private.md)。
