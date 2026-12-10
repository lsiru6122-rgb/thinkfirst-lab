# Stage 3 開發前核查

核查基準為原始 PPT、與原始附件 SHA-256 一致的 `docs/PRD.md`，以及已核對的私人 `main` 提交 `59ceb1b`。PPT 中的調查、示範指數及 A/B 數據未用作驗收結果。

| 版本比較 | 使用者可見變化 | 底層變化 |
| --- | --- | --- |
| Stage 2 `31dd91c` | 四題、Monaco 編輯器、實際執行及提交、候選行、變數追蹤、基本學習歷程 | FastAPI、獨立 Docker runner、SQLite、匿名擁有權、可攜交付 |
| Stage 2 → Stage 2.1 `0b8c434` | 同一 Chrome 或 Edge 設定檔重開時可查詢原身分的歷程 | 學生憑證從 `sessionStorage` 遷移至 `localStorage`，學生雜湊保留，教師仍受期限限制，資料結構沿用原卷 |
| Stage 2.1 → `main` `59ceb1b` | 新增 `Update_ThinkFirst_Lab.cmd` 及更新、備份和回退訊息，練習網頁的程式未變更 | Git 歷史關聯及快轉，PowerShell 5.1 原生命令相容，獨立映像校驗與 SQLite 還原驗證 |

| PRD 功能 | `59ceb1b` 狀態 | 核查依據 |
| --- | --- | --- |
| 首頁、題庫、四題規格與公開案例 | 已實作 | `/api/problems` 真實回傳公開題庫，題庫以歷程的完成題目標記 |
| 執行、提交、編輯、重設 | 已實作 | runner 選擇公開與隱藏測資，重設只改編輯器，隱藏案例不進學生回應 |
| AST、候選行與變數追蹤 | 已實作 | 語法錯誤、候選風險、真實測資結果分開顯示，追蹤出自隔離執行 |
| 容器隔離 | 已實作本機受控流程 | 預設 cgroup，另有受控 `process` 驗收模式。公開部署仍需獨立安全驗收 |
| 匿名身分、SQLite、歷程 | 已實作執行與提交查詢 | 現有 `learning` 卷及 WAL，原瀏覽器來源的匿名憑證與伺服器擁有權決定可查紀錄 |
| L1、L2、L3、輸出預測 | 部分實作 | 右欄及 API 路徑已建立，按鈕停用，三個寫入 API 回傳 501 |
| Redis 鎖階、冷卻、guard、Think-First 指數 | 尚未實作 | Compose 無 Redis，沒有預測、guard 或計分資料，提交 `score` 為空 |
| 教師聚合、篩選與匯出 | 部分實作 | 有教師登入 API、角色與班級權限，統計端點為 501，頁面顯示真實空狀態及規劃 |

## 核查結果

- 基準提交的 Pytest 兩項通過，包含重開 SQLite、超過舊版 24 小時期限、匿名擁有權及教師到期檢查。伺服器不讀取使用者 Windows 資料卷。若舊憑證或對應雜湊在 Stage 2 已遺失，該原身分仍需獨立驗收。 [Stage 2.1 持久化記錄](stage2.1.md)
- 基準提交的 Linux PowerShell 7.4.6 更新器六項通過。`59ceb1b` 的 GitHub Windows PowerShell 5.1 與 7 各通過同一組模擬 Docker 測試。團隊回報 Windows 已成功原地更新，三個容器健康、程式執行與公開測資正常。這項回報尚未包含原三筆歷程再次出現的結果。 [Windows 更新回歸](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/48522831213)
