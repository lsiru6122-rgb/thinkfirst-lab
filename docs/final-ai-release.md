# ThinkFirst Lab 最終 AI 正式版

專案委託人授權 PR #5 由維護者依自動化驗證直接合併，取消此次發布的隊員審查前置條件。準備發布時 GitHub 讀到的人工 review 列表為空。既有 Stage 1～5 人工驗收繼續使用原紀錄。 [私人 PR #5](https://github.com/lsiru6122-rgb/thinkfirst-lab/pull/5) · [實測來源](evidence/final-ai/windows-gemini.md)

Windows 隔離回驗使用 Google Gemini Free tier 的 `gemini-3.5-flash-lite`，三次 `live_https` 生成均由守門接受，平均 1,185.3 ms。最終標籤 `ai-final-handoff` 指向 PR #5 的合併提交。發布流程核對倉庫可見度與合併後 CI，從 GitHub 下載 ZIP、Git bundle 與 SHA-256 檔，完成比對才發布。 [競賽成果手冊](final-competition.md) · [私人 Release](https://github.com/lsiru6122-rgb/thinkfirst-lab/releases/tag/ai-final-handoff)

## Windows 3000 原地升級及啟用

原站使用成年團隊在本機展示。開啟 Docker Desktop，確認使用有可用額度且未啟用計費的 Gemini Free tier 專案。準備已用於 Windows 隔離回驗的金鑰，等隱藏提示出現才輸入。原站資料透過現有更新器、安全備份及同一學習資料卷保留。 [查詢 Google 專案額度](https://aistudio.google.com/rate-limit)

```powershell
& {
    Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab' -ErrorAction Stop
    $tagRef = 'refs/tags/ai-final-handoff'
    $mainRef = 'refs/remotes/origin/main'
    git fetch --no-tags origin "refs/heads/main:$mainRef" "$($tagRef):$tagRef"
    if ($LASTEXITCODE -ne 0) { throw '無法取得最終正式版。' }

    $tagged = git rev-parse --verify --quiet "$tagRef^{commit}"
    $target = git rev-parse --verify --quiet $mainRef
    if (-not $tagged -or $tagged -ne $target -or (git branch --show-current) -ne 'main') {
        throw '原站應位於 main，遠端 main 必須指向最終正式標籤。'
    }

    $raw = docker compose config --format json
    if ($LASTEXITCODE -ne 0) { throw '無法讀取 3000 原站設定。' }
    $plan = ($raw -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop
    $web = @($plan.services.web.ports | Where-Object { $_.target -eq 8080 -and $_.protocol -eq 'tcp' })
    if ($plan.name -ne 'thinkfirst-lab' -or $web.Count -ne 1 -or
        $web[0].host_ip -ne '127.0.0.1' -or "$($web[0].published)" -ne '3000' -or
        $plan.volumes.learning.name -ne 'thinkfirst-lab_learning') {
        throw '原站的 Docker 專案、連接埠或 SQLite 資料卷不符。'
    }

    .\Update_ThinkFirst_Lab.cmd -Associate
    if ($LASTEXITCODE -ne 0 -or (git rev-parse HEAD) -ne $tagged) {
        throw '更新已停止，請保留備份並依畫面指示回退。'
    }

    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\configure-windows-gemini.ps1 -ConfirmFreeTier
    if ($LASTEXITCODE -ne 0) { throw 'Gemini 啟用中止，請保留更新器的備份路徑。' }
    Invoke-RestMethod -Uri 'http://127.0.0.1:3000/health' -TimeoutSec 10 -ErrorAction Stop
}
```

Git 更新器沿用原 `.env` 並驗證 SQLite 備份。啟用工具把金鑰寫入 `%LOCALAPPDATA%` 中僅本機使用者及系統可存取的資料夾。Compose 以唯讀檔案掛入 API 容器，Compose 的本機覆寫只存檔案位置。Git、映像建置、瀏覽器和驗收日誌均不需要金鑰。啟用工具重建 API 並重啟網站代理，沿用原有 Runner、Redis、學習資料卷與班級資料。

## 一次端到端確認

沿用原瀏覽器設定檔與 3000 原網址，開始一個二分搜尋練習。用公開起始程式執行一次，再取 L1 提示。出現「AI 即時提示 · 已通過防洩題檢查」即為該筆練習通過模型與守門的證據，學習紀錄會標記該筆來源。遇到免費額度用盡、服務不可用或守門拒絕時，該筆會顯示「規則備援」，練習流程可繼續。

## 停用與回退

切換回規則備援可在原專案目錄執行以下命令。它移除工具建立的本機覆寫並重啟 API 與網站代理。既有匿名憑證與資料卷仍供原站讀取。

```powershell
Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\configure-windows-gemini.ps1 -Disable
```

如需退回 Stage 5，先完成 Gemini 停用，再依更新器的備份目錄與同一 SQLite 資料卷回退。更新當下失敗則使用更新器畫面顯示的復原命令。 [Windows 回退指令](stage4-release.md#回退)

## 發布前回歸

定向 Pytest 96 項通過，包含憑證檔讀取、配額耗盡改走規則備援及守門。Ruff 與 PowerShell 語法檢查通過。隔離 Compose 設定檢查確認原站連接埠和學習資料卷，只有 API 配置有憑證檔掛載。Windows CI 以受控命令檢查 PowerShell 5.1 及 7 的檔案權限和服務範圍。真實模型回應以另存的 Windows 三筆回驗為準。 [驗收紀錄](evidence/final-ai/windows-gemini.md)
