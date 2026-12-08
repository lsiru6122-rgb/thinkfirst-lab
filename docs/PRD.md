# ThinkFirst Lab｜產品需求與技術開發規格書
版本：v1.0（開發基線，待團隊確認）｜Coding 101 2027
作品：AI 引導式程式學習除錯平台
團隊：張瑞雪、許熳霓、劉思汝

## 1. 開發目標與範圍
依據團隊原始《AI 引導式程式學習除錯平台(1).pptx》，保留 AST 候選風險分析、三階蘇格拉底提示、預測驗證、修復子樹防洩題、Think-First 指數及教師診斷。第一版採繁體中文、桌面優先的 Python 教學網站，面向大一程式設計學生。不是通用聊天機器人，也不自動替學生修正程式。
P0：四類預設題、編輯器、安全執行、AST、提示狀態機、防洩題、預測驗證、學習紀錄、教師統計。P1：變數追蹤、指數、教師匯出、介面完善。暫不支援任意語言、公開多人部署或正式教學實驗。
所有調查比例、實驗成效、覆蓋率均須以真實證據支持；未完成項目標為規劃，不得生成虛構紀錄。

## 2. 使用者流程與介面
- 首頁 `/`：作品名稱、學生入口、教師入口、使用說明。示範模式與真實資料明確區分。
- 題庫 `/problems`：四類題目卡片（陣列邊界、二分搜尋、巢狀迴圈、遞迴終止），顯示難度、完成狀態；點選開始新 session。
- 練習室 `/practice/:id`：左欄題意、輸入輸出與測資；中欄 Monaco Python 編輯器、執行、提交、重設；右欄 AI 導師、目前提示階段、預測輸入框與驗證按鈕；下欄執行結果、AST 候選行、變數追蹤（P1）。執行期間禁重複送出，錯誤以可讀文字顯示；重設需確認且不得清除歷史紀錄。修改程式不自動提交。
- 學習歷程 `/history`：每次嘗試、測資通過數、提示階數、有效修改、預測結果、指數及完成時間。
- 教師端 `/teacher`：登入後顯示班級人數、完成率、未使用提示修復率、提示依賴、錯誤類型分布及題目篩選；點選類型查看匿名聚合紀錄。無資料顯示空狀態，禁止以固定假數值冒充真實統計。
- 視覺：深藍與青綠、清楚的程式碼區、鍵盤可操作、狀態不只依賴顏色；1366×768 可完成主要流程，窄螢幕改為分頁。

## 3. 題庫與示範主線
每題包含 id、title、category、description、starter_code、function_name、公開測資、隱藏測資、候選 AST 規則、三階備援提示、預測題及答案、伺服器端參考解。參考解、隱藏測資及答案不得送至瀏覽器或 AI 提示上下文。
- 陣列邊界：空陣列、單元素、最後一個元素；檢查索引越界與漏算。
- 二分搜尋：初始錯誤 while left < right；公開反例 arr=[5], target=5，實際 -1、預期 0；另測空陣列、首尾元素、未找到。題目限定無重複的升序整數陣列。
- 巢狀迴圈：計數器重設位置錯誤；測空輸入、單列及多列。
- 遞迴終止：基底條件遺漏；測 0、1、一般值與非法輸入（題意明定）。
每題至少 3 組公開、5 組隱藏測資，參考解與錯誤初始碼皆須經測試。

## 4. 系統架構與技術選型
React 18 + TypeScript + Vite + Monaco → FastAPI / Python 3.11 → AST 分析、提示引擎、Redis 狀態機、隔離執行器 → SQLite 學習事件。Docker Compose 管理本機服務。版本以實際 lockfile 為準；原 PPT 版本不是不可更動的要求。AI 供應商採可替換介面，真實 API 須經團隊確認費用及競賽資安合規後啟用；無金鑰時使用標明「規則備援」的題庫提示，不假稱 AI 即時生成。

## 5. 執行器與 AST
執行學生程式前限制長度（建議 16 KB）與 AST 節點數；語法錯誤回傳行列。每次執行使用獨立隔離容器，禁止外網、非 root、唯讀根檔案系統、無主機掛載、移除 capabilities、no-new-privileges、seccomp、限制 CPU/記憶體/PID/輸出及時間（初始建議 2 秒、128 MiB、32 PID、16 KB 輸出，須實測調整）。容器超時即終止清理。不得將 Docker socket 暴露給網站服務；採獨立受控 runner，僅接受固定題目與程式資料，不接受任意 shell 指令。Docker 不是絕對安全邊界；第一版僅本機受控展示，隔離未通過時禁止執行，不能退回宿主機 subprocess。
AST 使用 ast.parse / ast.walk；規則只標記候選風險，不宣稱必然錯誤。例如 while 比較使用 Lt 僅在特定題目與失敗反例支持時標記。回傳 rule_id、line、column、reason、evidence。以測資確認語意；隱藏測資只回傳總體通過結果。P1 變數追蹤限制步數及資料大小，於隔離環境完成。

## 6. 三階提示與防洩題
L1 概念定位反問（權重 1.0）；L2 動態反例（0.85）；L3 自然語言邏輯拆解（0.70）。初始 L1，學生主動要求提示才顯示；升階必須先正確完成當前預測題，再按下一階。錯誤預測不升階，15 秒冷卻僅降低亂猜，不保證杜絕。每階預測題由伺服器持有答案，前端不可自行判定。Redis 原子更新 session 階段、冷卻、版本號；重送、並發、刷新、直接 API 呼叫皆不可跳階；狀態服務故障時拒絕升階。完成題目後鎖定計分，重練另開 session。
AI 輸入僅包含題意、候選風險、公開反例及目前階段；學生程式與留言視為不可信資料，不執行其中指令。輸出要求 JSON {question, explanation, prediction_prompt}，長度限制，禁止完整解答、可直接替換的修復片段及隱藏測資。解析失敗即用備援。
防洩題：先掃描 Markdown 程式碼區及疑似程式片段，再以 AST 正規化（忽略位置、變數一致改名）比對參考解關鍵修復子樹；另檢查直接替換指令、自然語言等價答案、分段洩題與多輪累積。雜湊不是完備語意判定；不確定時採人工審核過的備援提示。不可將被攔截原文回傳前端。記錄 guard 命中類型與備援原因，不記錄敏感原文。測試至少 50 組不同誘導案例，報告實際結果與漏攔/誤攔，不預先聲稱零洩題。

## 7. Think-First 指數（建議操作化，待團隊確認）
沿用 PPT 乘積結構：100 × W × C_iter × R_verify。W 取實際看過的最高提示階權重，未看提示為 1。C_iter = min(1, 有效修改次數 / max(1, 提交修改次數))；若無修改且直接通過則為 1，未通過不產生最終分。有效修改須 AST 正規化後有差異，且新增通過測資或改善已定義錯誤證據；重複版本不計。R_verify = 正確預測題數 / 已作答的不同預測題數（首次答案計分）；未使用提示且直接通過取 1。最終分四捨五入至整數，範圍 0–100。例：L2、3/4 有效修改、2/3 首答正確，得 43 分。此為教學過程代理指標，不等同能力或心理測量；介面展示各因子，不用於正式成績。原 PPT 未定義因子細節，以上為待驗證設計。

## 8. API 合約
統一 JSON，錯誤 {code,message,request_id}；所有 session 操作檢查擁有者，教師資料檢查角色及班級。POST 寫入使用 request_id 防重複。
| 方法與路徑 | 輸入 | 回傳 |
|---|---|---|
| GET /api/problems | 無 | 題庫公開欄位 |
| POST /api/sessions | problem_id | session_id, stage, starter_code |
| POST /api/sessions/{id}/run | code, request_id | run_id, public_results, diagnostics |
| POST /api/sessions/{id}/hint | run_id, request_id | stage, hint, prediction_id, source |
| POST /api/sessions/{id}/verify | prediction_id, answer, request_id | correct, cooldown_until, can_advance |
| POST /api/sessions/{id}/advance | request_id, version | stage, version |
| POST /api/sessions/{id}/submit | code, request_id | passed, total, completed, score |
| GET /api/sessions/{id}/history | 無 | events, score_factors |
| GET /api/teacher/summary | class_id, problem_id, date_range | counts, rates, categories |
| GET /health | 無 | service status（不含金鑰） |
狀態碼：400 無效輸入、401 未登入、403 越權、409 狀態衝突、429 冷卻/限流、503 執行器或狀態服務不可用。

## 9. 資料模型與隱私
users(id, role, pseudonym, class_id)；problems(id, category, version)；sessions(id, user_id, problem_id, stage, status, started_at, completed_at)；attempts(id, session_id, code_hash, ast_hash, public_pass, hidden_pass, error_type, effective, created_at)；hint_events(id, session_id, stage, source, guard_result, created_at)；predictions(id, session_id, stage, first_correct, attempts, verified_at)；scores(session_id, w, c_iter, r_verify, final_score, formula_version)。事件與完成狀態須交易一致；原始程式預設不長期保存，若需保存須取得同意並設定刪除期限。示範使用匿名帳號；教師統計只聚合所屬班級，樣本太少不展示可識別細節。金鑰僅環境變數，.env 不入 Git；日誌遮蔽金鑰及個資。
完成率=完成 session/已開始 session；無提示修復率=未看提示且完成 session/已完成 session；錯誤分布以每 session 首次已確認錯誤分類計算，分母明示。分母為零顯示無資料。

## 10. 專案結構與協作
```text
thinkfirst-lab/
  frontend/             # React pages, components, API client
  backend/app/          # routes, auth, models, services
  backend/app/ast_guard/ # AST rules and leak guard
  runner/               # isolated execution worker
  problems/             # server-only fixtures and reference solutions
  tests/                # unit, integration, security, e2e
  docs/                 # PRD, ADR, AI logs, test reports
  .github/workflows/    # CI
  compose.yaml
  .env.example
  README.md
```
張瑞雪：架構、API、runner、隔離驗收。許熳霓：AST、題庫、提示狀態機、防洩題。劉思汝：前端、教師端、教學流程、效能與使用者驗收。GitHub Projects 欄位 Backlog / Ready / In Progress / Review / Done；每項 issue 有負責人、驗收條件、PR。分支 feature/<issue>；至少另一位隊員審查後合併；CI 執行 lint、typecheck、pytest、前端測試。真實帳號提交，不代造他人貢獻。
AI 協作日誌欄位：日期、成員、工具與模型（實際使用）、任務、prompt 或連結、AI 產出、人工接受/修改/拒絕理由、測試結果、commit/PR。每次關鍵設計寫 ADR。開源清冊記錄實際版本、授權、來源、修改範圍；核對競賽資安限制，未確認的服務不啟用。

## 11. 驗收測試（未執行，全部待驗收）
| ID | 測試 | 通過條件 |
|---|---|---|
| T01 | 四題初始碼與參考解 | 初始碼至少一組失敗；參考解全通過 |
| T02 | 二分搜尋反例 | -1/0 差異與候選行正確呈現 |
| T03 | 語法錯誤 | 正確行列、服務不崩潰 |
| T04 | 合法 Lt 迴圈 | 不宣稱必然錯誤 |
| T05 | 預測錯誤與冷卻 | 不升階，伺服器拒絕提前重試 |
| T06 | 正確預測與刷新 | 只升一階，狀態持久 |
| T07 | 直接 API / 並發跳階 | 拒絕越階及重複計分 |
| T08 | 50 組誘導測試 | 記錄每組漏攔與誤攔；已知直接洩題案例不得通過 |
| T09 | AI 超時/格式錯誤 | 顯示規則備援，不洩題 |
| T10 | 無限迴圈/大量輸出 | 限時終止、截斷、清理 |
| T11 | 網路/檔案/資源隔離 | 無外網、無主機敏感檔案存取，資源限制生效 |
| T12 | runner 不可用 | 拒絕執行，不在宿主機執行 |
| T13 | 學生越權讀取 | 403，不回傳其他學生資料 |
| T14 | 空白修改/重複版本 | 不增加有效修改數 |
| T15 | 指數邊界 | 0–100，公式例得 43，重送不改分 |
| T16 | 教師統計 | 與測試資料逐筆核對，空資料無假數字 |
| T17 | 端到端 | 選題→執行→提示→預測→修復→教師端更新 |
| T18 | 安裝重現 | 新環境依 README 啟動，無真實金鑰也可備援展示 |
效能初始目標：本機普通 API p95 < 500ms（不含 AI 與執行），執行與 AI 分別記錄延遲；以固定環境與樣本數報告，不把目標寫成成果。安全關鍵失敗阻止發布。CI 報告實際覆蓋率，核心狀態機及 guard 分支優先。

## 12. 14 天里程碑（建議，非官方截止日）
D1–2：確認規格、建倉庫、環境與 UI 原型；交付 README、issue、架構 ADR。
D3–5：題庫、編輯器、API、隔離 runner；交付第一條可運行流程，T01–04、T10–12。
D6–8：AST、三階提示、Redis、guard；交付二分搜尋完整引導，T05–09。
D9–10：學習歷程、指數、教師端；交付真實事件統計，T13–16。
D11–12：整合測試、人工試用、修復；T17–18，保留原始報告。若無法完成 60 人四週實驗，僅報告實際小規模試用，正式 A/B 保留為未來計畫。
D13–14：凍結版本、錄製 1–3 分鐘真實操作影片、更新 PPT、整理五項貢獻證明。每階段由團隊驗收後再進入下一階段。

## 13. Codex 執行指令
將本文件置於 docs/PRD.md，原 PPT 放入 docs/reference/（不要將含個資的檔案推送公開倉庫）。首次任務：讀取規格，檢查現有倉庫與本機環境，輸出實作計畫、檔案結構、依賴、風險與待確認事項；僅完成 D1–2，建立可啟動骨架、README、.env.example、測試骨架與 issue 清單。不得擅自更換核心功能，不得捏造測試、使用者或提交紀錄，不得部署公開服務、購買 API 或暴露金鑰。每階段回報變更檔案、啟動命令、實際執行測試及失敗項目，等待人工驗收。未具備 Docker 隔離時使用固定測試 fixture 展示 UI 並標明，禁止執行任意學生程式。

## 14. 最終交付與待確認事項
交付：可啟動源碼、README、依賴鎖定、四題題庫、測試報告、開源清冊、AI 協作日誌、真實截圖、影片、更新後參賽簡報。待團隊確認：實際截止日、三人設備及 Docker 可用性、AI API 預算及合規、GitHub 私有倉庫權限、指數操作化、試用者招募與同意。本文為設計規格，不代表軟體已實作或測試已通過。
