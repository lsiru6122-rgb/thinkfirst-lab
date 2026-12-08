# 第二階段開發報告

範圍為 D3–5，並依本階段需求提前實作變數追蹤與獨立啟動。依 [PRD](PRD.md) 及 [原始 PPT](reference/README.md) 保留深藍青綠、三欄練習室、右側導師與底部結果分頁。第二階段人工驗收前，第三階段功能保留介面和合約。

## 第一階段補充核驗

| 項目 | 實際核驗與補充 |
| --- | --- |
| 專案結構及 Git | 確認第一階段 `main` 位於 `ce384bc`、工作區乾淨，PPT 與 PRD 副本和原始附件逐檔一致。runner、題目、測試及文件目錄均存在。 |
| 服務啟動 | 原有 Vite 開發及預覽連接埠可用。首頁、題庫、練習室、教師端、歷程、健康檢查及題型 API 皆回 200。Compose 設定可解析。 |
| 依賴、環境、README | uv 鎖定同步成功，npm 編譯成功，`.env` 受 Git 排除，確認 README 具原生及 Compose 流程。第二階段追加 Windows 腳本、API／runner 連線、憑證、跨來源及真正的執行操作。 |
| 測試與互動 | 第一階段 Ruff、ESLint、TypeScript、建置、pytest 3／3、Vitest 2／2、Playwright 3／3 通過。實測題庫跳轉、深層頁刷新、編輯、重設及窄螢幕鍵盤操作。 |

## 交付與檔案

| 功能 | 修改及新增檔案群 | 行為與驗收摘要 |
| --- | --- | --- |
| 四題與資料邊界 | `problems/catalog.json`、`problems/private/`、`problems/README.md`、`backend/app/catalog.py`、`routes/problems.py` | 每題有題意、錯誤初始碼、輸入輸出、知識點及錯誤類別。共 13 組公開與 20 組隱藏測資。前端 API 只有公開欄位。 |
| 執行、提交與隔離 | `runner/broker.py`、`docker_engine.py`、`sandbox_worker.py`、兩份 runner Dockerfile、`backend/app/services/runner_client.py`、`services/practice.py` | 用獨立容器逐組執行。回傳實際輸出、預期值、錯誤、受限狀態與耗時。提交回傳總體數量，隱藏案例和參考解留在伺服器。 |
| AST 與追蹤 | `backend/app/ast_guard/analysis.py`、`runner/sandbox_worker.py`、`frontend/src/components/PythonEditor.tsx`、`PracticeResults.tsx` | 語法錯誤行列、題目限定候選、可連到公開失敗證據。AST 版本指紋與歷程關聯。真實變數、回圈、條件、呼叫／遞迴逐步觀察及定位行。 |
| 權限、冪等、資料 | `backend/app/config.py`、`main.py`、`errors.py`、`routes/practice.py`、`services/access.py`、`body_limit.py`、`store.py` | 匿名 token、教師測試憑證、角色及班級檢查。執行和提交依 request ID 防重，並發有個別 session 及 broker 上限。SQLite 保存事件摘要。 |
| 實際前端互動 | `frontend/src/api.ts`、`pages/Practice.tsx`、`Problems.tsx`、`Records.tsx`、`Home.tsx`、`components/ProblemGrid.tsx`、`Shell.tsx`、`styles/` | 原版面接實際 API，加入等待、連線失敗、錯誤狀態、重設、題庫完成標籤和匿名歷程。教師頁維持空狀態。 |
| 專案移植與驗收 | `README.md`、`scripts/start-windows.ps1`、`docker-compose.yml`、`.env.example`、前後端 Dockerfile、`frontend/nginx.conf`、`vite.config.ts`、`vercel.json`、`tests/`、`frontend/tests/`、`.github/workflows/ci.yml` | 支援 GitHub 私有管理、源碼 ZIP、本地 Docker Compose 與環境變數 API。CI 定義包含真實 Docker 和 Chromium。原 `compose.yaml` 已由 `docker-compose.yml` 接替。 |
| 證據與協作 | 本報告、`docs/phase-2-tests.md`、`docs/evidence/phase-2/`、`docs/ai-log.md`、`docs/adr/0002-execution-and-trace.md`、`docs/phase-2-review.md`、`docs/open-source.md`、`docs/deployment.md` | 保留實測結果、真實截圖、錯誤修正、AI 使用、授權、成本假設與三人待審事項。 |

## 啟動、驗收與已知限制

Windows 可用 PowerShell 啟動腳本，Linux 或具 Docker Desktop 的主機可用 Compose。使用流程、環境變數、測試指令與匯出方式見 [README](../README.md)。實際結果及畫面見 [測試報告](phase-2-tests.md)。

- **Cloud 的 cgroup 障礙。** Rootless Docker 的資源旗標可提交，但實測容器讀到記憶體 8 GiB、PID 無配額、CPU 速率為兩顆。預設 cgroup 模式因此拒絕啟用。在本機驗收期間明確選用單程序模式，由容器內硬限制及 seccomp 驗證，已完成此模式的實際隔離測試。對外仍需在具 cgroup 委派的主機核驗和獨立安全審查。
- **教學執行的範圍。** 題目採純 Python 函式合約，常見內建函式與資料結構可用。檔案、網路與模組匯入受限制。每個測資用新的容器，提交時間包含 Docker 啟動成本。公開結果欄位只計公開案例的實測耗時。
- **匿名與教師。** 各瀏覽器分頁的匿名憑證可在刷新後繼續讀歷程，有效期 24 小時。教師 API 保留角色及班級門檻，診斷統計和正式登入仍待後續開發。發佈前須確認匿名事件保存期限、小樣本保護及正式認證。
- **跨瀏覽器與 CI。** Chromium 桌面及窄螢幕是本次驗收環境。Windows Docker Desktop 實機、其他主流瀏覽器及 GitHub Actions 待隊員確認。資料未用於試用者成效、覆蓋率或正式效能聲明。
- **後續正式網站。** 已備 Vercel + HTTPS API、Compose + HTTPS 代理兩條路徑。公開部署、正式 URL、採購與維護費用待團隊簽核。[部署規劃](deployment.md)

## 第三階段準備

- 保留 `hint`、`verify`、`advance` 路徑的輸入格式、角色與 session 擁有權檢查；授權後回 501 說明待開放。右側的 L1–L3 與預測欄保留。
- `analyse` 與候選規則接收版本與公開證據，可供第 3 階段共用。一致改名正規化、參考修復子樹比對、語意與多輪洩題檢查、備援與至少 50 組誘導測試需另行實作。
- 已記錄提交與 AST 指紋，待確認 Redis 版本、刷新合約、15 秒冷卻、預測首答、SQLite 事件一致性與 Think-First 各因子。教師統計待使用已授權班級的真正聚合資料。

待團隊核對平台行為、題目、隔離與部署條件，再開始下一階段。[三人分工與人工驗收](phase-2-review.md)

## 完整專案目錄

下方列出 Git 可匯出的完整檔案。工作區的 PPT 原附件、依賴匣與本地資料另依 README 管理。

```text
thinkfirst-lab/
  .github/
    workflows/
      ci.yml
  backend/
    app/
      ast_guard/
        README.md
        __init__.py
        analysis.py
      routes/
        __init__.py
        health.py
        practice.py
        problems.py
      services/
        __init__.py
        access.py
        body_limit.py
        practice.py
        runner_client.py
        store.py
      __init__.py
      catalog.py
      config.py
      errors.py
      main.py
    .python-version
    Dockerfile
    pyproject.toml
    uv.lock
  docs/
    adr/
      0001-foundation.md
      0002-execution-and-trace.md
    evidence/
      phase-2/
        01-catalog.png
        02-run.png
        03-ast.png
        04-trace.png
        05-history.png
        06-syntax.png
        07-connection-error.png
        08-mobile.png
        09-timeout.png
        10-recursion.png
        concurrency.txt
        failed-checks.txt
        playwright.txt
        pytest.txt
        windows-parse.txt
    reference/
      README.md
    PRD.md
    ai-log.md
    backlog.md
    deployment.md
    open-source.md
    phase-1.md
    phase-2-review.md
    phase-2-tests.md
    phase-2.md
  frontend/
    src/
      components/
        PracticeResults.tsx
        ProblemGrid.tsx
        PythonEditor.tsx
        Shell.tsx
        States.tsx
        TabBar.tsx
      pages/
        Home.tsx
        Practice.tsx
        Problems.tsx
        Records.test.tsx
        Records.tsx
      styles/
        base.css
        layout.css
        practice.css
      App.tsx
      api.ts
      main.tsx
    tests/
      e2e/
        practice.spec.ts
    Dockerfile
    eslint.config.js
    index.html
    nginx.conf
    package-lock.json
    package.json
    playwright.config.ts
    tsconfig.json
    vercel.json
    vite.config.ts
  problems/
    private/
      solutions/
        array-boundary.py
        binary-search.py
        nested-loops.py
        recursion.py
      cases.json
    README.md
    catalog.json
  runner/
    README.md
    __init__.py
    broker.Dockerfile
    broker.py
    docker_engine.py
    sandbox.Dockerfile
    sandbox_worker.py
  scripts/
    start-windows.ps1
  tests/
    conftest.py
    test_api.py
    test_ast.py
    test_docker_runner.py
  .dockerignore
  .env.example
  .gitignore
  README.md
  docker-compose.yml
```

## 變更清單

依第一階段提交 `ce384bc` 比對，A 為新增、M 為修改、D 為刪除、R 為重新命名。

```text
M	.dockerignore
M	.env.example
M	.github/workflows/ci.yml
M	.gitignore
M	README.md
M	backend/Dockerfile
M	backend/app/ast_guard/README.md
A	backend/app/ast_guard/__init__.py
A	backend/app/ast_guard/analysis.py
A	backend/app/catalog.py
A	backend/app/config.py
M	backend/app/errors.py
M	backend/app/main.py
A	backend/app/routes/practice.py
M	backend/app/routes/problems.py
A	backend/app/services/__init__.py
A	backend/app/services/access.py
A	backend/app/services/body_limit.py
A	backend/app/services/practice.py
A	backend/app/services/runner_client.py
A	backend/app/services/store.py
M	backend/pyproject.toml
M	backend/uv.lock
D	compose.yaml
A	docker-compose.yml
A	docs/adr/0002-execution-and-trace.md
M	docs/ai-log.md
A	docs/deployment.md
A	docs/evidence/phase-2/01-catalog.png
A	docs/evidence/phase-2/02-run.png
A	docs/evidence/phase-2/03-ast.png
A	docs/evidence/phase-2/04-trace.png
A	docs/evidence/phase-2/05-history.png
A	docs/evidence/phase-2/06-syntax.png
A	docs/evidence/phase-2/07-connection-error.png
A	docs/evidence/phase-2/08-mobile.png
A	docs/evidence/phase-2/09-timeout.png
A	docs/evidence/phase-2/10-recursion.png
A	docs/evidence/phase-2/concurrency.txt
A	docs/evidence/phase-2/failed-checks.txt
A	docs/evidence/phase-2/playwright.txt
A	docs/evidence/phase-2/pytest.txt
A	docs/evidence/phase-2/windows-parse.txt
A	docs/open-source.md
A	docs/phase-2-review.md
A	docs/phase-2-tests.md
A	docs/phase-2.md
M	frontend/Dockerfile
M	frontend/nginx.conf
M	frontend/playwright.config.ts
M	frontend/src/api.ts
A	frontend/src/components/PracticeResults.tsx
M	frontend/src/components/ProblemGrid.tsx
M	frontend/src/components/PythonEditor.tsx
M	frontend/src/components/Shell.tsx
M	frontend/src/pages/Home.tsx
M	frontend/src/pages/Practice.tsx
M	frontend/src/pages/Problems.tsx
M	frontend/src/pages/Records.test.tsx
M	frontend/src/pages/Records.tsx
M	frontend/src/styles/layout.css
M	frontend/src/styles/practice.css
A	frontend/tests/e2e/practice.spec.ts
D	frontend/tests/e2e/scaffold.spec.ts
A	frontend/vercel.json
M	frontend/vite.config.ts
M	problems/README.md
M	problems/catalog.json
A	problems/private/cases.json
A	problems/private/solutions/array-boundary.py
A	problems/private/solutions/binary-search.py
A	problems/private/solutions/nested-loops.py
A	problems/private/solutions/recursion.py
M	runner/README.md
A	runner/__init__.py
A	runner/broker.Dockerfile
A	runner/broker.py
A	runner/docker_engine.py
A	runner/sandbox.Dockerfile
A	runner/sandbox_worker.py
A	scripts/start-windows.ps1
M	tests/conftest.py
M	tests/test_api.py
A	tests/test_ast.py
A	tests/test_docker_runner.py
```
