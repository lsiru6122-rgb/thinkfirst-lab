# AI 協作紀錄

| 日期 | 執行者與工具 | 任務與提示來源 | 產出 | 人工審查 | 驗證與 Git |
| --- | --- | --- | --- | --- | --- |
| 2026-12-08 | Codex。具體模型識別未提供 | 本次會話第一階段委託與上傳的 PRD、PPT | 規格核對、Phase 1 骨架、CI、測試及待辦計畫 | 待團隊驗收。採納、修正與理由由實際審查者記錄 | 本機結果見 [第一階段交付](phase-1.md)。提交訊息為 `Initialize ThinkFirst Lab phase 1 scaffold`。 |
| 2026-12-08 | Codex。具體模型識別未提供 | 本次會話第二階段需求與原始 PPT、PRD | 新增四題、隔離 worker、私有 broker、AST、執行追蹤、匿名權限、學習紀錄、Windows 腳本及部署規劃 | 待張瑞雪、許熳霓、劉思汝人工審查。採納或修正理由由實際審查者補記 | 提交訊息為 `Implement ThinkFirst Lab phase 2 debugging workflow`。本機結果與失敗修正記錄見 [第二階段測試](phase-2-tests.md)。 |

第二階段人工待檢重點為現有三欄版型、公開證據與 AST 候選區分、隔離限制和伺服器私有資料。Cloud 發現 cgroup 旗標未生效後，保留預設 cgroup，新增可自驗的本機單程序模式。建置儲存不足時調整快取與安裝層，再執行實際測試。決策及修改理由見 [ADR 0002](adr/0002-execution-and-trace.md)。

## 第二階段備份與移植

2026-12-08 由 Codex 補上 Windows 雙擊啟停、SQLite schema 與初始化入口、私人 Git 歷史還原流程及對外部署預算，並實際從解壓副本驗證啟停、公開測資及資料保留。操作限制、測試日誌和團隊待驗項見 [可移植性交付](stage2-handoff.md)。本次作業依使用者回報的第二階段初步人工驗收繼續進行。Windows 實機及第三階段功能留待團隊驗收。

## Stage 2.1 學習歷程修復

2026-12-09 由 Codex 依團隊回報的 Windows Docker Desktop 人工驗收，重現舊版匿名歷程在瀏覽器重開後查無紀錄的情形，調整匿名憑證的保存及驗證，並加入跨瀏覽器和 API 重啟的回歸測試。實機回報中的三筆操作屬於團隊驗收。修復版的 Windows 驗收由團隊進行。 [根因、修改和實際測試](stage2.1.md)

## Stage 3

2026-12-10 由 Codex 對照 PPT、PRD 與 `59ceb1b`，補上三階提示、Redis 鎖階、Docker 動態反例、AST 防洩題與思考指數。測試發現跨輪片段若隔著其他欄位，原先會被未審核用語防線拒絕，但分類無法辨識累積風險。已補上跨欄位掃描並重驗。團隊成員的程式審查、Windows 實機資料核對及模型供應商決定由成員在私人 PR 留下實際結果。 [開發與驗收](stage3.md)

## Stage 4

2026-12-12 由 Codex 依原 PRD 製作教師班級管理、真實事件報表、CSV 與外部模型單次回驗工具。班級歸屬使用新增的 SQLite 表，教師資料採匿名聚合與小樣本限制。團隊回報暫無核准的供應商或配額。HTTP 模擬、CI 技術驗收與後續外部實測分別標記。Windows Stage 4 試跑及同儕審查留待團隊記錄實際結果。 [Stage 4 開發及驗收](stage4.md) · [班級統計決策](adr/0003-class-reporting.md)

2026-12-14，Codex 整理團隊回報的 Windows 3004 結果、核對報表與 CSV 的首答門檻、補上匿名作答者去重回歸，並在隔離副本核對資料庫升級與回退。供應商保持未啟用。正式發布與原站更新使用私人 PR、版本標籤、ZIP 回驗和既有 Windows 更新器。 [發布回歸](evidence/stage4/test-results.md#2026-12-14-發布回歸) · [交付手冊](stage4-release.md)

## Stage 5

2026-12-14，Codex 在獨立分支實作歷程雙游標、讀取重試及教師首答狀態，並編寫隔離安裝、舊 SQLite 往返與覆蓋率檢查。測試改用固定的時間加識別碼排序，以驗證同時間資料也能完整翻頁。首輪瀏覽器回歸的攔截規則已改為比對 API 路徑，保留對 401 及既有憑證復原的驗證。安裝測試使用題庫實際測資數，包含遞迴題的 4 組公開及 5 組隱藏案例。 [Stage 5 私人 PR](https://github.com/lsiru6122-rgb/thinkfirst-lab/pull/4) · [實際驗收來源](stage5.md)

## AI 供應商回驗準備

2026-12-14，Codex 對照已發布的 Stage 5、PRD 與供應商定價條款，選定 Gemini 3.5 Flash-Lite 作為成年團隊的免費展示候選。獨立分支補上提示輸入欄位限制、三階公開案例與 Windows 本機一次性容器工具。自動化證據使用模擬 HTTP 回應，實際外部呼叫紀錄待免費專案憑證。 [選型與隔離回驗](ai-provider.md)

## 最終 AI 正式發布

團隊回報 Windows 隔離環境使用 Gemini Free tier 的 `gemini-3.5-flash-lite` 完成三階 `live_https` 回驗。L1 1,487 ms、L2 1,049 ms、L3 1,020 ms，三筆均為 `source=ai` 及 `guard_result=accepted`。平均 1,185.3 ms，樣本為三次。Codex 依這份回報保存結果，補上本機後端憑證掛載、配額備援回歸、來源標示與私有封存下載驗證。專案委託人取消本次隊員審查前置，以 GitHub 實際紀錄為準。 [Windows 證據](evidence/final-ai/windows-gemini.md) · [發布與部署](final-ai-release.md)
