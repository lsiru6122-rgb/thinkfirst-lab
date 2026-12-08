# 第二階段備份與可移植性交付

交付檔為 `ThinkFirst_Lab_Stage2.zip`。套件內的 `thinkfirst-lab/` 是可直接解壓運行的專案。外層 `ThinkFirst_Lab_Stage2_History.bundle` 保存可驗證的 Git 歷史。前兩筆開發提交為 `ce384bc` 與 `fc30177`。推送私人倉庫與新增團隊成員的方式見 [GitHub 私人倉庫](github-private.md)。

## 壓縮包內容

| 項目 | 位置 |
| --- | --- |
| 前端 | `frontend/` 的 React、Monaco、頁面、測試、Vite 及部署設定 |
| 後端與 AST | `backend/app/`，AST 位於 `backend/app/ast_guard/` |
| 隔離及題庫 | `runner/`、`problems/`，含容器映像定義、四題、公開及隱藏測資和參考解 |
| 資料庫結構及初始化 | `backend/app/services/schema.sql`、`backend/app/init_db.py`。FastAPI 啟動與命令列初始化共用同一份 schema |
| 依賴及配置 | `frontend/package-lock.json`、`backend/uv.lock`、`docker-compose.yml`、各 Dockerfile、`.env.example` |
| Windows 入口 | `Start_ThinkFirst_Lab.cmd`、`Stop_ThinkFirst_Lab.cmd` 及 `scripts/`。完整教學見 [Windows 安裝與操作](windows-local.md) |
| AI 開發與驗收證據 | `tests/`、`frontend/tests/`、第一、二階段報告、實際測試日誌及截圖、AI 協作紀錄、開源元件清單 |
| 規格及部署文件 | 原始 PRD、技術決策、階段待辦、[對外部署規劃](deployment.md) |
| Git 備份 | 外層 `ThinkFirst_Lab_Stage2_History.bundle` |

封裝以版本管理的檔案為準。實際 `.env`、API key、權杖、帳密、執行期 SQLite 資料與學生紀錄不在壓縮包。PDF／PPT 原附件、依賴目錄、編譯暫存與本機瀏覽器記錄也排除。PRD 及協作文件中保留團隊自行提供的作品署名，專案題庫與 Git 歷史建議僅存放在團隊私人倉庫。

現有報告紀錄第一、二階段的實際結果。這次補做的乾淨目錄啟動、Git 還原與封裝核對見下方。

## 乾淨目錄的驗證結果

以交付內容解壓到不同資料夾，使用獨立 Compose 專案、連接埠及新資料卷。第二階段原有驗收服務仍可用。驗證環境為 Debian 13 與 Docker Engine 29.9.2、Compose 2.40.3、Python 3.11.18、Node.js 24.22.3、Chromium 156。Windows Docker Desktop 實機仍待團隊核對。

| 驗證 | 實際結果 |
| --- | --- |
| 乾淨 Compose 啟停 | 實際在 Linux PowerShell 7.4.6 執行啟動、停止與再次啟動腳本。從解壓副本重建 API 與 sandbox 映像。前端與 broker 源碼在本次交付未修改，沿用第二階段對應的映像。Cloud 建置使用工作階段代理 CA，原始 Dockerfile 保留可攜設定。 |
| 全新 SQLite | 首次啟動建立空白的 `actors`、`sessions`、`attempts` 三張表。原生 CLI 另初始化空資料庫兩次，保留空表。 |
| 真實公開執行 | 二分搜尋原始碼通過 1/3，單元素實際 `-1`。修復碼通過 3/3，單元素實際 `0`。重啟後兩筆合成驗證紀錄仍存在於獨立資料卷。 [Compose 日誌](evidence/stage2-handoff/compose-check.txt) |
| 前後端鎖定安裝 | 在解壓副本執行 uv 鎖定安裝及 `npm ci`。Ruff、ESLint、TypeScript、Vite Build 通過。 |
| Pytest／Vitest | 後端 API、AST 14 項與 Vitest 2 項通過。完整 Docker 測試歷史另存第二階段報告。 [Pytest](evidence/stage2-handoff/pytest.txt) [Vitest](evidence/stage2-handoff/vitest.txt) |
| Playwright | 從乾淨目錄重建網站後，基本 UI／API 5 項通過。另 2 項屬另行啟用 Docker 的套件，本次由上方獨立 Compose 實跑核對主要執行流程。 [Playwright](evidence/stage2-handoff/playwright.txt) |
| 隔離限制 | Cloud 未委派容器 cgroup 配額，本次本機重測使用已有 CPU 時間、記憶體與 seccomp 硬限制的單程序 Docker 驗收模式。完整 cgroup 與獨立安全審查留待公開上線前完成。 |

交付後可使用外層 SHA-256 檔核對完整性。在解壓資料夾中複製 bundle 可驗證 Git 歷史並推送至指定私人倉庫。
