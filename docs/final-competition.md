# ThinkFirst Lab 競賽成果與展示證據

## 專案成果

| 功能 | 可展示的技術成果 | 證據 |
| --- | --- | --- |
| 四類除錯題與安全執行 | Python 公開測資比較、沙盒隔離、逐行追蹤及 AST 風險定位 | [Stage 2](phase-2.md) |
| 三階學習提示 | L1 引導定位、L2 沙盒驗證反例、L3 分步推演，並由 Redis 鎖階和後端預測判定 | [Stage 3](stage3.md) |
| 防洩題與學習歷程 | 正規化 AST 修復子樹、程式與直接指令掃描、跨輪檢查、允許措辭；匿名紀錄分頁與 Think-First 指數 | [Stage 5](stage5.md) |
| 教師報表 | 班級授權、匿名聚合、日期與題型篩選、三人門檻及 CSV | [Stage 4](stage4.md) |
| 真實 AI | 隔離 Windows 以 Gemini Free tier 完成公開題境三階驗證；核對 guard 與提示來源 | [Windows 回驗](evidence/final-ai/windows-gemini.md) |

## 系統架構

```mermaid
flowchart LR
    UI["React / TypeScript / Monaco"] --> API["FastAPI"]
    API --> AST["Python AST 分析"]
    API --> Runner["受控 Runner"]
    Runner --> Sandbox["單次 Docker 沙盒"]
    API --> State["Redis 提示狀態"]
    API --> DB["SQLite 匿名歷程與班級資料"]
    API --> Tutor["三階導師與防洩題守門"]
    Tutor --> Gemini["Gemini HTTPS"]
    Tutor --> Rules["審核後的本機規則備援"]
```

沙盒執行學生程式並隔離網路。API 從執行紀錄提取公開輸入及 AST 風險，供應商使用這些欄位與當階措辭選項。授權、參考解、隱藏測資、預測答案與學習歷程由後端保存。使用者可從提示與歷程辨識該筆真實 AI 或規則來源。

## 簡報可以引用的數字

- Windows Gemini 隔離回驗共 3 次真實呼叫，通過 3/3，延遲 1,487、1,049、1,020 ms，平均 1,185.3 ms。樣本只有本次公開題境各一階。 [Windows 回驗](evidence/final-ai/windows-gemini.md)
- Stage 5 的 Windows 原站由使用者確認升級後仍能讀取原匿名身分與學習歷程。Stage 4 的班級、日期、CSV、三人門檻及 Docker 重啟保留依既有證據。 [Stage 4 Windows 記錄](evidence/stage4/windows-3004.md) · [Stage 5 交付](stage5.md)
- 最終套件包含依賴鎖檔與版本可重現來源。測試項目、結果和最終輸出依私人 Release 所連結的合併後 CI。 [正式 Release](https://github.com/lsiru6122-rgb/thinkfirst-lab/releases/tag/ai-final-handoff)

## 可重現的示範順序

以二分搜尋公開起始程式展示一筆失敗測資、候選風險行與追蹤，再取提示，展示來源及預測解鎖。於合成班級展示匿名統計或使用已存的 Stage 4 驗收證據。日後錄製時從實際操作或現有證據擷取畫面，為規則備援與模型提示使用畫面顯示的來源文字。

## 清冊與限制

- 依賴版本及授權以 `backend/uv.lock`、`frontend/package-lock.json` 及開源清冊為準。Gemini 經 HTTPS 接入，既有後端使用 httpx。 [開源清冊](open-source.md) · [AI 協作紀錄](ai-log.md)
- Google Free tier 的額度依專案，可用輸入與輸出改善產品。此配置適用於成年團隊的封閉展示及公開合成驗證。學生範圍、資安與同意條件需另依主辦方與學校要求確認。 [供應商條款](https://aistudio.google.com/docs/terms)
- 三次延遲是回驗樣本。教學效果、跨模型比較、可靠度或大規模壓測需另設計實驗。GitHub 的審查與貢獻依實際紀錄。
- 3000 部署範圍是 Windows 本機受控展示。Docker 沙盒與匿名小樣本門檻用於本專案既定範圍，公開執行服務另需隔離與營運評估。 [原 PRD](PRD.md)
