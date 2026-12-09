# Stage 2.1 學習歷程修復

2026-12-09，團隊回報 Windows Docker Desktop 的第二階段本機驗收結果。錯誤版二分搜尋執行 1/3，修復後執行 3/3，提交 8/8，三筆在學習歷程可見。重啟網站後畫面顯示「暫無學習紀錄」，健康檢查仍顯示連線。本次驗證使用原 Stage 2 提交 `31dd91c` 的程式重現，團隊的 Windows 資料卷留在原機。

## 問題根因

學習歷程由 SQLite 的 `sessions.owner` 隔離。Stage 2 前端只從 `sessionStorage` 讀取匿名 bearer 憑證。啟動腳本開啟新分頁，或使用者關閉再開啟瀏覽器時，該分頁可能沒有舊憑證。歷程頁在沒有憑證時直接顯示空狀態，開新練習又會建立另一個擁有者。健康檢查不依賴學習歷程身分，因此仍會顯示連線。此外，Stage 2 會讓學生與教師憑證都在 24 小時後失效。舊版簽發新憑證時還可能清除過期憑證的雜湊。

先前的 Linux Compose 驗收重用了原 API 憑證，因此能看到重啟後仍在卷中的資料。本次加入全新分頁和瀏覽器完整重開，重現查無紀錄的畫面。

| 檢查 | 結果 |
| --- | --- |
| Compose | API 的 `/var/lib/thinkfirst` 掛載 `learning` 命名資料卷。SQLite 位於 `/var/lib/thinkfirst/thinkfirst.sqlite3`。同一 Docker 引擎與 Compose 專案會重用資料卷。換目錄若改變預設專案名稱，可能會接到新的資料卷。 |
| Windows 啟停 | `.cmd` 透過 `RemoteSigned` 呼叫 PowerShell。停止使用 `docker compose stop`，啟動使用 `up -d --build --wait`。腳本不包含資料卷刪除。 |
| 初始化 | FastAPI 啟動設定 WAL，再執行現有的 `CREATE TABLE/INDEX IF NOT EXISTS`。本次修復沿用原資料表及索引。 |
| 路徑 | Compose 的路徑在 Linux 容器內，Windows Docker Desktop 將資料卷保存在其 Linux 引擎。原生啟動預設讀寫專案的 `.data/`。 |
| 請求身分 | 前端用 `Authorization: Bearer` 查詢匿名歷程。練習 `session_id` 定位會話，伺服器再核對擁有者。Cookie 未參與此流程。 |

## 修復與舊資料

- 新版只把匿名學生的憑證保存於同一瀏覽器設定檔、同一網站來源的 `localStorage`。舊分頁第一次載入時可把原憑證遷入。若該設定檔已有另一個新版憑證，原分頁仍可使用自己的憑證，兩個擁有者各自保留。
- 後端只存憑證雜湊。學生記錄在仍可驗證對應雜湊時可繼續查詢，教師憑證維持原有 24 小時限制。若舊憑證已遺失或舊版已清掉雜湊，原紀錄即使留在資料庫，也無法安全地認領給新的匿名身分。
- 使用原 Compose 專案及原卷直接更新，保留 `.env`、瀏覽器分頁、原網址與時間戳。歷程查詢暫時收到 401 時會保留瀏覽器憑證，接回舊卷後可再次驗證。SQLite 無需執行資料轉換。 [Windows 安全更新及唯讀備份](windows-local.md#6-從第二階段安全更新)

## 修改檔案

| 檔案 | 變更 |
| --- | --- |
| `frontend/src/api.ts` | 保存及遷移匿名憑證。歷程查詢收到 401 時保留原憑證供復原。 |
| `backend/app/services/store.py` | 匿名學生保持同一雜湊擁有者。教師憑證維持到期檢查與清理。 |
| `tests/test_api.py` | 驗證重開既有 SQLite 時的紀錄與權限，並測試跨過舊版到期時間。 |
| `frontend/tests/e2e/practice.spec.ts` | 以實際 API 事件驗證瀏覽器重開、舊分頁遷移及新設定檔隔離。 |
| `README.md`、`docs/windows-local.md` | 說明可信 ZIP 校驗、單檔解除封鎖、備份及既有安裝更新。 |
| `docs/stage2.1.md`、`docs/ai-log.md`、`docs/evidence/stage2.1/` | 修復報告、AI 協作及迴歸證據。 |

## 回歸結果

驗證平台為 Debian Linux、Docker Engine 29.9.2、Compose 2.40.3、PowerShell 7.4.6 與 Chromium 156。執行測試使用現有的 Docker `process` 驗收模式。本次 Linux 驗證無法驗證 Windows Docker Desktop 的實際退出與重開。

| 測試 | 實際結果 |
| --- | --- |
| 舊版重現 | 兩項 Playwright 測試在新分頁及重開 Chromium 後查無歷程。同一分頁重新整理仍看得到紀錄。Pytest 在模擬超過 24 小時後收到 401。 [失敗紀錄](evidence/stage2.1/before.txt) |
| 後端 Pytest 和 Ruff | 25 項通過，包含 Docker 真實執行、提交、資源限制和 SQLite 重開。獨立匿名身分讀不到原會話，教師憑證如期失效。 [Pytest 日誌](evidence/stage2.1/pytest.txt) |
| 前端建置 | ESLint、TypeScript、Vitest 2 項、Vite Build 通過。 [前端檢查](evidence/stage2.1/frontend.txt) |
| Playwright 與真實 Docker runner | 9 項通過，包含二分搜尋的 AST 候選與追蹤、8/8 提交、Docker 逾時、舊分頁遷移及瀏覽器重開。暫時的 401 由測試注入，取消注入後可再次查詢真實紀錄。 [Playwright 日誌](evidence/stage2.1/playwright-compose.txt) |
| 舊卷升級及重啟 | 隔離 Compose 中用 Stage 2 實際執行、修復及提交，得到 1/3、3/3、8/8。測試備份 SQLite 目錄後保留 `.env` 和同一卷，重建 API、切換到修復版網頁，原分頁讀回三筆逐欄相同的事件及完成時間。重新整理、關閉並重開 Chromium、用 PowerShell 停止和重新啟動網站均保留紀錄。另一設定檔查不到原有紀錄。 [Compose 實測](evidence/stage2.1/compose.txt) |

初次 Docker 測試遇到 Cloud 磁碟不足。後續使用隔離專案和既有的鎖定映像，唯讀掛載測試副本的 API 源碼及新版前端建置產物，並核對兩者可供容器內的非 root 使用者讀取。更新測試也在原頁籤重新整理，以確保載入新版前端。過程保留原 Compose 資料卷。

交付 ZIP 包含 `thinkfirst-lab/` 完整源碼及 `ThinkFirst_Lab_Stage2.1_History.bundle`。在 Windows 依安裝文件核對獨立 SHA-256 檔，再更新原安裝。

Windows 實機請依更新文件逐項確認，特別是原本三筆紀錄是否可查詢，以及退出與重新啟動 Docker Desktop 後能否重用資料卷。 [Windows 驗收步驟](windows-local.md#6-從第二階段安全更新)
