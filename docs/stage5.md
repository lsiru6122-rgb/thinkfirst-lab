# Stage 5 開發與競賽證據

本輪在 `feature/stage5-hardening` 開發，基準為 Stage 4 候選 `a0bd166`。Stage 4 的 Windows 3004 實機結果沿用原紀錄。Stage 5 使用 CI 的匿名技術驗收帳戶與隔離 SQLite。 [Stage 5 PR #4](https://github.com/lsiru6122-rgb/thinkfirst-lab/pull/4) · [Stage 4 Windows 3004](evidence/stage4/windows-3004.md)

## 功能與資料相容性

- 學習歷程的執行／提交與提示／預測可各自往較早或較新頁翻閱。首次開啟每區讀 30 筆，失敗時可重試並保留當前頁。題庫的完成功能沿用相同 API，初始只載入每類最近一筆。
- `GET /api/history` 及 `GET /api/sessions/{session_id}/history` 保留既有欄位，新增 `limit`（1–100）、`before_run` 和 `before_learning`，回傳 `next_run_cursor` 與 `next_learning_cursor`。日期相同時用固定的事件識別碼排序。伺服器只接受同一匿名身分及查詢範圍內的游標。
- SQLite 以新增索引支援教學事件查詢。Stage 4 與 Stage 5 往返測試使用同一個隔離 SQLite 檔、原匿名憑證及既有班級。正式站升級及回退沿用原更新器、原瀏覽器設定檔及網址。 [Windows 3000 交付手冊](stage4-release.md)
- 教師端首答正確率區分「尚未作答」、「樣本不足」及有效的百分比。既有三人門檻與 CSV 的空白值契約沿用。
- Docker 沙盒重新資格確認失敗時拒絕後續執行。Redis 中斷時保留 SQLite 的已驗證狀態，需待 Redis 可用才可升階。規則備援維持啟用，外部模型的真實回驗待核准。

## 重現與驗證來源

最新的完整測試、安裝回驗與延遲實測見 [Stage 5 實際測試紀錄](evidence/stage5/test-results.md)。

| 驗證 | 資料與來源 |
| --- | --- |
| 分頁與權限 | 隔離資料庫以 108 筆嘗試、108 筆提示及另一匿名身分驗證翻頁、同時間事件、其他身分游標及重啟後讀取。前端自動化另驗證分頁可分開操作、讀取失敗及重試。 [API 測試](../tests/test_history.py) · [前端測試](../frontend/src/pages/Records.test.tsx) |
| 資料庫相容性 | 從 Stage 4 原始碼建立學習紀錄及班級。Stage 5 使用同一憑證讀取原紀錄並寫入新事件，回退 Stage 4 後仍可查閱，再次啟動 Stage 5 後核對分頁、SQLite 完整性、外鍵及班級。 [資料庫往返測試](../tests/test_stage5_upgrade.py) |
| 防洩題與計分 | 在 CI 保留每個測試的預期與實際判斷、分類、通過狀態，以及核心 Python 模組的行與分支覆蓋率。報告使用測試識別碼。 [CI 設定](../.github/workflows/ci.yml) |
| 完整安裝 | CI 從 Git 歷史產生候選 ZIP、Git bundle 和 SHA-256。從 bundle 重做 ZIP 並逐位元核對，再用解壓原始碼建立全新的 Docker Compose 專案。使用公開題庫及私有測試用參考解驗證四題，重新啟動後查閱原紀錄。 [封存與安裝驗證](../scripts/verify-stage5-install.sh) |
| 效能 | Docker Compose 的回送位址以 5 次暖機及 30 次量測記錄題庫、歷程及教師報表的 HTTP 狀態碼、p50 與 p95。結果由 CLI 產生，量測區間只包含一般 API 請求。 [量測程式](../scripts/stage5-smoke.py) |

在具 cgroup v2 的 Linux 及 Docker Compose 可重現候選安裝檢查。輸出目錄用於保存 ZIP、校驗值及測試結果。

```bash
bash scripts/verify-stage5-install.sh /tmp/thinkfirst-stage5-evidence
```

## 競賽素材索引

- 二分搜尋的異常、三階提示、預測與修正，以及 Docker 重啟後的舊歷程，沿用團隊的 Stage 3 Windows 實機結果。 [Stage 3 驗收](stage3.md)
- 班級管理、三人門檻、日期篩選與 CSV，引用 Stage 4 Windows 3004 紀錄和 Chromium 畫面。 [人工驗收](evidence/stage4/windows-3004.md) · [CI 畫面](evidence/stage4/test-results.md#實際畫面)
- 展示 Stage 5 時，用受控測試帳戶展示舊紀錄翻頁及載入重試。引用實際的 CI、guard 報告、覆蓋率、API 延遲與乾淨安裝結果。以實機資料支持學習成效的數字另需團隊同意、樣本與原始紀錄。 [PRD 驗收項目](PRD.md#11-驗收測試未執行全部待驗收) · [PR #4 的檢查](https://github.com/lsiru6122-rgb/thinkfirst-lab/pull/4/checks)
- 依賴版本、授權來源與 Codex 修改紀錄已編入專案。人工審查及隊員貢獻使用自己的實際 GitHub 紀錄。 [開源清冊](open-source.md) · [協作紀錄](ai-log.md)
