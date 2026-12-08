# 第一階段交付與驗收

範圍為 PRD 的 D1–2。規格來源為上傳的 [PRD v1.0](PRD.md) 與 [原始 PPT](reference/README.md)。原檔已逐檔比對。PPT 共 15 張，第 8、12、15 張為空白，其他投影片的文字、表格與圖片均已核對。

## 七項交付

啟動與可重現的驗證指令見 [README](../README.md)。

| 項目 | 檔案與變更 | 如何驗證 | 未決事項 |
| --- | --- | --- | --- |
| 1 規格與風險 | `docs/PRD.md` 保存原檔，`docs/reference/` 保存原 PPT。本文與 `docs/adr/0001-foundation.md` 記錄差異及架構決策。 | 比對原附件與副本，逐項閱讀下表及 PRD T01–T18。 | 調查與實證原始資料、API 狀態與指數邊界須確認。 |
| 2 電腦與依賴 | 下方記錄 Cloud 的工具、實際套件版本與 Docker 限制。`frontend/package-lock.json` 與 `backend/uv.lock` 鎖定依賴。 | 以 npm 與 uv 重裝，用 Docker 探測 daemon 與控制器。 | 三台成員電腦尚未驗證。此 Cloud 的 CPU、記憶體及 PID 限額不可用。 |
| 3 專案結構 | 建立 `frontend/`、`backend/app/`、`runner/`、`problems/`、`tests/`、`docs/` 與 CI 目錄。 | 對照 README 目錄並查看 `git ls-files`。 | runner、正式題目、AST、Redis 與 SQLite 服務待實作。 |
| 4 前後端骨架 | `frontend/` 提供 Vite、React、TypeScript 與同源代理。`backend/app/` 提供兩個唯讀 API 和錯誤格式。`compose.yaml` 管理 Web 與 API。 | 啟動後檢查 `/health`、`/api/problems` 及 SPA 深層路由。 | 工作階段、寫入 API、教師登入與資料權限待接入。 |
| 5 設計系統與介面 | `frontend/src/styles/` 定義深藍、青綠、文字、焦點及響應式版型。`src/pages/` 提供五個路由，練習室使用 Monaco 並有輸出分頁。 | 以 1366×768 驗收三欄。以 390×844 驗收分頁、鍵盤及重設確認。 | 難度暫定。只有二分搜尋有初始碼和公開範例，編輯值隨頁面離開而清除。 |
| 6 版本、啟動與測試 | 本機 Git `main`、`README.md`、`.env.example`、`.gitignore`、CI、pytest、Vitest、Playwright。 | 執行 README 測試指令與 `git log -1`。`git check-ignore` 可確認 PPTX 與 `.env` 被排除。 | GitHub Actions 待私有倉庫連線後驗證。 |
| 7 待辦、驗收及協作 | `docs/backlog.md` 包含 12 項待辦、T01–T18、三人主責與交叉審查。`docs/ai-log.md` 留存本次協作。 | 團隊核對依賴、主責、測試對應與 D3 開始條件。 | GitHub Issues、看板及人工審查待啟動。 |

## 規格差異與技術風險

| 核對事項 | 第一階段採用的基線與後續決策 |
| --- | --- |
| PPT 調查與教學實證 | PPT 第 2 張的 N=120、78%，第 7 張的 60 人、84% 對 46%、58%、65% 與 p < 0.01，都缺原始資料與分析可供本次核對。第 5 張的 42% 與 88 分是簡報畫面中的值。它們均未進入產品統計或測試成果。PRD §9、§12 要求用匿名真實事件報告。 |
| PPT 的防洩題與覆蓋率敘述 | PPT 提到 AST 雜湊、冷卻「杜絕亂猜」及核心覆蓋率 100%。PRD 將雜湊定位為候選檢查，15 秒冷卻降低亂猜，並要求至少 50 組誘導的實測與漏攔、誤攔紀錄。計畫加入直接替換、等價解、多輪累積和備援審查。 |
| 靜態 AST 與真實錯誤 | PPT 的 `Lt` 掃描是示意。PRD 要求依題目及執行證據標候選風險。合法的 `Lt` 迴圈須獨立驗證，確認錯誤需依測資。解析資源限制、語法錯誤行列與公開證據格式仍待實作。 |
| 沙盒預熱與單次隔離 | PPT 提及預熱池，PRD 要求每次執行使用獨立隔離容器。後續可評估映像或基礎設施預熱；每次工作的隔離與清理驗收照常。此 Cloud 的 rootless Docker 可跑 Web 和 API，但缺容器 CPU、記憶體與 PID 限額能力。T10–T12 尚待在具資源控制的機器驗證。 |
| API 寫入、刷新與身分 | PRD 要求所有 POST 以 `request_id` 防重，但建立 session 列表只有 `problem_id`。升階需 `version`，既有合約未定義刷新如何取目前版本、提示、冷卻與預測狀態。D3 前確認建立 session 的去重鍵、狀態讀取、學生歷程索引、教師登入及 401／403 規則。 |
| 提示起始與公開反例 | PRD 初始 L1 等待主動請求，而 hint API 要求 `run_id`。建議由團隊確認首輪是否必須先成功取得執行紀錄、語法錯誤如何提供 L1，以及 L2 動態反例的公開化條件。模型資料只取公開題意、公開反例、候選證據及階段。 |
| Redis 與 SQLite 一致性 | Redis 原子更新與 SQLite 事件交易是不同邊界。D6 前規劃事件去重、完成與計分鎖定、資料寫入順序及故障恢復，為重送、逾時、刷新及狀態服務失效編寫測試。 |
| 指數位置與公式邊界 | PRD §1 將指數列 P1，§12 排入 D9–10。待團隊確認凍結條件，計畫仍保留指數頁及 T14、T15。看過提示後完成但未作答時，`R_verify` 的分母為零，需定義計分結果。有效修改所採錯誤改善標準與重試後的首答歸計待確認。 |
| 教師統計與資料保護 | 題意提供完成率與無提示修復率分母，提示依賴定義、小樣本門檻、班級與日期篩選口徑仍待確認。正式試用要有同意及留存期限，教師只取得授權班級的匿名聚合。 |
| AI 供應商與依賴 | 模型、費用、資料外傳範圍及競賽合規需團隊確認。無金鑰時的規則備援仍是產品驗收項。PPT 中的套件版本為提案，已安裝版本依鎖檔。前端目前延遲載入 Monaco，編譯後編輯器 JS 約 2.82 MB，gzip 約 733 kB，需在後續實測首開延遲。 |

## 開發環境實測

- Cloud 為 Debian 13 x86-64。檢查時有 3 個邏輯核心、9.7 GiB 記憶體、約 7.5 GiB 工作區可用空間。
- Node.js v24.22.3、npm 11.19.1、Git 2.56.1、uv 0.13.9、Chromium 156.0.8078.79。系統的 `python3` 為 3.12.14，已用 uv 安裝 Python 3.11.18，並用它建立專案虛擬環境。
- 主依賴實際為 React 18.3.1、TypeScript 5.9.3、Vite 7.3.8、Monaco 0.58.0、FastAPI 0.165.2、Uvicorn 0.56.0。其餘套件見兩份鎖檔。
- Docker Engine 29.9.2 為 rootless，Compose v2.40.3。daemon 回報 cgroup v2、driver `none`，`CPUCfsQuota`、`MemoryLimit`、`PidsLimit` 均為 `false`。Compose 的 Web/API 啟動驗證僅涵蓋可信任的第一階段程式。Redis 與 SQLite 尚未作為應用資料服務使用。
- Cloud 中 npm、uv 與 Chromium 快取使用 `/workspace/work/`。Compose 的直接建置初次遇到代理憑證 `UnknownIssuer`，以暫存 Dockerfile 在套件安裝步驟掛載 Cloud CA 後建置成功。TLS 驗證全程開啟，CA 沒有寫入映像。此工作階段可用 `/workspace/work/compose-cloud/override.yaml` 重現代理設定，保留專案原有的 Compose 入口。

## 實際驗證結果

| 驗證 | 本機結果 |
| --- | --- |
| 鎖定安裝 | `npm ci` 在乾淨目錄完成，`uv sync --locked` 與 `uv lock --check` 成功。 |
| 後端 | Ruff 通過。pytest 3／3 通過，涵蓋程序健康、公開欄位及停用路由的錯誤合約。 |
| 前端 | ESLint、TypeScript 型別檢查及 Vite build 通過。Vitest 2／2 通過，涵蓋學習歷程與教師空狀態。Vite 報告 Monaco 延遲載入區塊超過 500 kB。 |
| Chromium | Playwright 3／3 通過，涵蓋四題型讀取、重新整理深層路由、Monaco 編輯與取消／確認重設、按鈕停用、窄螢幕分頁鍵盤及空狀態。另在 1366×768 與 390×844 檢查首頁、練習室、教師頁，頁面水平溢出皆為 0 px。 |
| 啟動 | Vite 開發模式與編譯後預覽的 API 健康及四題型回應正常。Compose 設定驗證通過，兩個服務實際啟動，`/health`、`/api/problems` 與 `/practice/binary-search` 均回 200。 |
| GitHub Actions 與產品驗收 | Actions 尚待連接私有倉庫。T01–T18 仍待驗收，產品效能、覆蓋率、教學成效及隔離成果留待實測。 |

## 人工驗收

1. 開啟首頁與題庫，核對題型名稱、語氣與繁體中文。
2. 開啟二分搜尋，查看公開範例、編輯 Python、取消與確認重設。核對執行、提交及提示控制項為停用。
3. 將視窗縮窄，在練習室面板上按方向鍵切換。核對學習歷程與教師端為空狀態。
4. 審閱本頁風險、PRD 與三人待辦。團隊確認後才開始下一階段。
