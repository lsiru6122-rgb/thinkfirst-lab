# Stage 4 交付與 Windows 3000 升級

Stage 4 提供教師端班級管理、匿名成效報表及 CSV。2026-12-14，團隊回報 Windows 3004 的班級統計、日期篩選、三人隱私門檻、CSV 和 Docker 重啟後資料保留均已通過。 [Windows 實機紀錄](evidence/stage4/windows-3004.md) · [自動化測試](evidence/stage4/test-results.md)

## 首答正確率與外部 AI

同一班級、題目及日期範圍下，三位匿名學生有練習時可看整體成效。首答正確率另計該範圍內真正作答預測的不同匿名身分。少於三位作答時，畫面顯示「無資料」，CSV 的正確率留空。作答題數仍可供核對分母。三位以上作答且全部答錯時，報表會正確顯示 0%。 [班級隱私決策](adr/0003-class-reporting.md)

外部 AI 接入及防洩題守門已備妥，預設本機配置使用 PRD 允許的規則備援。目前暫無核准的外部供應商或配額，回驗工具回傳 `pending_configuration` 和 `outbound_request=false`。供應商 HTTP 格式、錯誤處理及 guard 已用受控測試核對。真實外部 HTTPS 呼叫、供應商回執與延遲待有核准配置後驗證。 [供應商設定與回驗](stage4.md#外部-ai-接入與實測) · [PRD §4 與 T18](PRD.md)

## 最終審查與發布

- 教師報表及 CSV 共用角色、班級範圍、篩選和隱私判斷。API 與 CSV 測試涵蓋 0、少於 3 與達到 3 位不同預測作答者，也涵蓋同一人跨練習作答及 0% 的有效結果。
- SQLite 在原資料庫新增班級相關資料表，保留既有匿名身分的雜湊、練習、提示、分數及完成狀態。沒有班級快照的舊練習仍可由原匿名身分查詢。
- Compose 的 SQLite 路徑、原站連接埠及學習資料卷沿用。新版也沿用匿名憑證的瀏覽器儲存鍵及原站來源。Windows 更新器先備份並回驗 SQLite，再更新程式碼。
- 發布保留完整 Git 歷史。依 PRD §10，私人 PR 由另一位隊員審查並通過 CI 後，以 merge commit 合入 `main`。這是程式碼審查，3004 的實機結果已記錄。 [私人 PR #3](https://github.com/lsiru6122-rgb/thinkfirst-lab/pull/3)
- 發布者將 `stage4-handoff` 標籤指向 PR #3 實際合入 `main` 的提交。標籤觸發私人 Release 的打包流程，確認倉庫可見度及提交來源，驗證 ZIP、Git bundle 和 SHA-256，下載比對成功後才發布 Release。 [封存流程](../.github/workflows/stage4-backup.yml)

## 3000 原地升級

等私人 PR 合併且 Stage 4 Release 發布後，開啟 Docker Desktop，使用新的 PowerShell 視窗。保留原瀏覽器設定檔與原網址，包含原本的主機名稱及連接埠。以下指令先核對正式站配置，再執行同一套 Windows Git 更新器。

```powershell
Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab'
$raw = docker compose config --format json
if ($LASTEXITCODE -ne 0) { throw '無法讀取原站 Compose 設定。' }
$plan = ($raw -join "`n") | ConvertFrom-Json
$web = $plan.services.web.ports | Where-Object { $_.target -eq 8080 }
if ($plan.name -ne 'thinkfirst-lab' -or "$($web.published)" -ne '3000' -or
    $plan.volumes.learning.name -ne 'thinkfirst-lab_learning') {
    throw '原站的 Docker 專案、連接埠或 SQLite 資料卷不符。'
}
.\Update_ThinkFirst_Lab.cmd
if ($LASTEXITCODE -ne 0) { throw '更新中止，請依畫面保留備份及使用回退指令。' }
Invoke-RestMethod -Uri 'http://127.0.0.1:3000/health' -TimeoutSec 10
```

畫面顯示健康檢查通過後，可用原本分頁重新整理並繼續使用。原站沿用自己的 `.env` 與資料卷。更新器的 `Verified SQLite backup` 會顯示 `D:\Thinkfirst\ThinkFirst-backups` 下的備份目錄，請留存該路徑。3003、3004 使用各自的 Compose 專案及資料。 [增量更新機制](windows-update.md)

## 回退

更新途中失敗時，使用更新器畫面列出的 `-Rollback` 指令。以一般 Git 目錄為例。

```powershell
Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\.git\thinkfirst-update-recovery.ps1 -ProjectPath (Get-Location).Path -Rollback
```

若更新當下已成功，之後才發現問題，可用同一次更新備份內的 `update.json` 恢復回退狀態。先關閉其他更新器視窗。下列指令確認備份屬於原站及目前版本，驗證壓縮檔雜湊，並使用同一支受保護的回退程式。

```powershell
Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab'
$backup = Read-Host '貼上這次更新顯示的 Verified SQLite backup 目錄'
$recordPath = Join-Path $backup 'update.json'
$record = Get-Content -LiteralPath $recordPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
$current = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $current -ne $record.Target -or
    $record.Plan.Project -ne 'thinkfirst-lab' -or $record.Plan.Port -ne '3000' -or
    $record.Plan.Volume -ne 'thinkfirst-lab_learning') {
    throw '備份與目前的 3000 原站不符。'
}
$archive = Join-Path $backup 'learning.tar.gz'
$checksum = (Get-Content -LiteralPath "$archive.sha256" -Raw -ErrorAction Stop).Trim() -split '\s+'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256 -ErrorAction Stop).Hash -ne $checksum[0]) {
    throw 'SQLite 備份校驗失敗。'
}
if (Test-Path -LiteralPath '.\.git\thinkfirst-update.json') {
    throw '已有未完成的更新。請使用該次更新畫面列出的回退指令。'
}
if (-not (Test-Path -LiteralPath '.\.git\thinkfirst-update-recovery.ps1' -PathType Leaf)) {
    throw '找不到本次更新器留下的回退程式。'
}
Copy-Item -LiteralPath $recordPath -Destination '.\.git\thinkfirst-update.json' -ErrorAction Stop
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\.git\thinkfirst-update-recovery.ps1 -ProjectPath (Get-Location).Path -Rollback
if ($LASTEXITCODE -ne 0) { throw '回退停止，請保留備份及畫面訊息。' }
```

回退會切回更新前的本機程式版本，繼續掛載同一份 SQLite 資料。升級後已寫入的個人學習紀錄也由原卷保留。Stage 3 程式在回退期間只提供原本的學生功能，Stage 4 的班級資料會在再次升級後可查詢。備份檔及其中的 `.env` 請留在本機。
