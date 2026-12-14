# Stage 5 實際回歸與安裝紀錄

2026-12-14，私人 PR #4 的 `772ef05` 在 GitHub Actions 完成 `checks` 與 `clean-install`。兩個工作均通過。測試用班級、帳戶及序列受控，整合環境以 Docker cgroup 與 Redis 執行。 [CI #20](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291653306)

## 回歸

- Pytest 129 項、Vitest 6 項、Playwright 11 項通過。包括匿名憑證重開瀏覽器、同時間紀錄分頁、Redis 冷卻與恢復、Docker 資源檢查、教師權限及 CSV。 [測試日誌](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291653306/job/151660376596)
- 54 個防洩題負例均被攔阻，12 個允許案例均通過。所量測的 AST guard、計分、導師及 Redis 狀態模組的綜合覆蓋率為 91%。防洩題守門檔為 98%，計分模組為 100%。 [分類與覆蓋率原檔](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291653306/artifacts/16753134644)
- 真實 cgroup 探測確認容器以 UID 65532 運作、CPU 時間上限為 2 秒，且檔案、網路、程序及記憶體限制的驗證結果均通過。 [沙盒資格檢查](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291653306/job/151660376596)

## 乾淨安裝與資料保留

由 Git bundle 還原相同提交的候選 ZIP，逐位元比對並驗證 SHA-256。解壓後重建獨立的 Compose 專案，四題都以 Docker 真實執行，並使用規則提示。以下數值由自動化技術驗收產生。 [安裝日誌](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291653306/job/151660376163)

| 題目 | 初始公開測資 | 修正後完整提交 | 提示來源 |
| --- | --- | --- | --- |
| array-boundary | 1/3 | 8/8 | `rules` |
| binary-search | 1/3 | 8/8 | `rules` |
| nested-loops | 2/3 | 8/8 | `rules` |
| recursion | 2/4 | 9/9 | `rules` |

Compose 重啟後，4 位測試帳戶的執行、提交、提示及計分與重啟前一致，原卷識別及 `.env` 雜湊相同，SQLite 完整性及外鍵檢查通過。另用實際 Stage 4 API 產生舊資料，完成 Stage 5 升級、Stage 4 回退及 Stage 5 再次升級。 [候選封存與實測 JSON](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291653306/artifacts/16753343068)

## API 延遲

在 2 CPU 的 GitHub Actions Linux Docker 環境，對同一份四帳戶、四題測試資料進行本機 HTTP 量測。每個端點先暖機 5 次，再量測 30 次。以下路徑的請求只讀取資料，涵蓋 HTTP、API 與 SQLite。 [實測 JSON](install-report.json)

| API | 樣本 | p50 | p95 | HTTP 結果 |
| --- | --- | --- | --- | --- |
| `/api/problems` | 30 | 2.468 ms | 4.332 ms | 200 × 30 |
| `/api/history?limit=30` | 30 | 4.368 ms | 5.265 ms | 200 × 30 |
| `/api/teacher/summary?class_id=local` | 30 | 4.510 ms | 4.923 ms | 200 × 30 |

## 迭代修正

- 第一次 Chromium 回歸的攔截只匹配舊的歷程網址，無法模擬帶分頁參數的 401。修正後使用 API 路徑匹配，並驗證畫面上的重試。 [修正前的 CI](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49288922088)
- 乾淨安裝的初次檢查固定假設每題都是 3 個公開案例。遞迴題實際為 4 個公開與 5 個隱藏案例。改為使用題庫讀出的公開案例數與真實提交結果。 [修正前的安裝結果](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49290272311)
- 第二次安裝曾以固定通過數檢查重啟。最終改為逐一比對首次驗收時保存的歷程與指數。 [修正前的重啟結果](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49291154454)

Windows 3004 的人工驗收沿用 Stage 4 的紀錄。供應商在本輪測試停用，正式外部 AI 呼叫仍待核准。 [Windows 3004](../stage4/windows-3004.md) · [Stage 5 開發報告](../../stage5.md)
