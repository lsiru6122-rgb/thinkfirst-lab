# Windows Git 增量更新

這個流程沿用 `D:\Thinkfirst\thinkfirst-lab`，將現有階段版本連接到團隊私人倉庫的 `main`。日常更新由 Git 取得，Release ZIP 留作階段備份。

## 1. 安裝 Git 並保留原分頁

安裝 Git for Windows，保留安裝程式中的 Git Credential Manager。安裝後重新開啟 PowerShell，以便使用新版 `git`。也可執行 `winget install --id Git.Git --exact --source winget`。 [Git for Windows 安裝頁](https://git-scm.com/install/windows)

開啟原來的 Docker Desktop Linux 引擎，以及存有舊學習歷程的 Chrome 或 Edge 分頁。第一次由 Stage 2 更新時，請保留原分頁、瀏覽器設定檔與原網址，包含連接埠。升級後在該分頁重新整理，讓 Stage 2.1 沿用仍在分頁裡的匿名身分。

## 2. 在原目錄執行一次初始化

在 PowerShell 貼上下方整個區塊。Git 第一次抓取私人倉庫時，依 Git Credential Manager 的提示在瀏覽器登入有此倉庫讀取權限的 GitHub 帳號。登入後回到 PowerShell 等候更新完成。 [GitHub 的 Git Credential Manager 說明](https://docs.github.com/en/get-started/git-basics/caching-your-github-credentials-in-git)

```powershell
$ErrorActionPreference = 'Stop'
$project = 'D:\Thinkfirst\thinkfirst-lab'
Set-Location -LiteralPath $project
if (-not (Test-Path -LiteralPath 'Start_ThinkFirst_Lab.cmd' -PathType Leaf)) {
    throw '請確認這是原本的 ThinkFirst Lab 專案目錄。'
}
$url = 'https://github.com/lsiru6122-rgb/thinkfirst-lab.git'
if (-not (Test-Path -LiteralPath '.git')) {
    git init --initial-branch=main
    if ($LASTEXITCODE -ne 0) { throw 'Git 初始化失敗。' }
}
$origin = & {
    $PSNativeCommandUseErrorActionPreference = $false
    git config --get-all remote.origin.url
}
if ($LASTEXITCODE -eq 1) {
    git remote add origin $url
    if ($LASTEXITCODE -ne 0) { throw '無法設定 GitHub 連線。' }
} elseif ($LASTEXITCODE -ne 0 -or $origin -notin @($url, ($url -replace '\.git$', ''))) {
    throw '原本的 origin 指向其他位置，請先核對 git remote -v。'
}
git fetch --no-tags origin 'refs/heads/main:refs/remotes/origin/main'
if ($LASTEXITCODE -ne 0) { throw '無法取得私人倉庫，請檢查 GitHub 登入與讀取權限。' }

$savedEncoding = [Console]::OutputEncoding
try {
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
    $source = git show 'refs/remotes/origin/main:scripts/update-windows.ps1'
    if ($LASTEXITCODE -ne 0) { throw '找不到最新版更新器。' }
} finally {
    [Console]::OutputEncoding = $savedEncoding
}
$updater = Join-Path ([IO.Path]::GetTempPath()) ('ThinkFirst-updater-' + [guid]::NewGuid().ToString('N') + '.ps1')
try {
    ($source -join [Environment]::NewLine).TrimStart([char]0xFEFF) | Set-Content -LiteralPath $updater -Encoding UTF8
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File $updater -ProjectPath $project -Associate
    if ($LASTEXITCODE -ne 0) { throw '更新未完成，請查看上方訊息。' }
} finally {
    if (Test-Path -LiteralPath $updater) { Remove-Item -LiteralPath $updater }
}
```

原目錄若是 Release ZIP 解出的檔案，更新器會先逐一比對正式的 Stage 2 或 Stage 2.1 檔案，再把原目錄接到對應的原始提交。比對不符會停下，讓你先確認本機檔案。已用 Git 管理的安裝會沿用現有的提交歷史。若先前用 bundle 建立專案，請用 `git remote -v` 核對本機 bundle 的 `origin`，確認後以 `git remote set-url origin https://github.com/lsiru6122-rgb/thinkfirst-lab.git` 連到團隊私人倉庫，再重跑初始化區塊。

## 3. 日常更新

在同一個專案目錄雙擊 `Update_ThinkFirst_Lab.cmd`。更新器會檢查本機分支和程式檔，再抓取 `origin/main`。已有最新版本時會直接結束。

有新版本時，更新器會核對 Docker 引擎、實際 SQLite 資料卷和網站位址。停機前會以獨立的 `python:3.11-slim-bookworm` 映像，在備份目錄用測試資料庫驗證封存及還原。Docker 本機若尚無此映像，首次更新會從 Docker Hub 下載。

停機後，更新器以唯讀方式掛載原資料卷，把整個 SQLite 資料目錄及 `.env` 備份到 `D:\Thinkfirst\ThinkFirst-backups\` 下的時間戳記目錄。更新器驗證壓縮檔完整性，在暫存目錄還原 SQLite 並執行 `PRAGMA integrity_check`，再產生 `learning.tar.gz.sha256`。備份通過後才以 fast-forward 套用 Git 提交、重建並啟動服務，核對原資料卷及 `.env` 並檢查網站的 `/health`。備份含本機設定與學習資料，請保存在本機。

看到健康檢查通過後，在保留的原分頁按 **Ctrl+R**，先核對原有學習歷程，再驗收新增練習與重啟。若舊分頁的匿名憑證已遺失，資料庫仍可能保有舊紀錄，此情形請保留原卷與備份並獨立回報。

## 4. 更新失敗與安全回退

若更新器顯示本機有修改、分支分歧或資料卷不符，請保留現有檔案，按畫面訊息核對設定或回報問題。備份工具檢查失敗時，服務維持原狀。停機後備份失敗時，更新器會保留原版本，並嘗試重啟更新前正在執行的服務。若自動恢復失敗，可用原目錄的 `Start_ThinkFirst_Lab.cmd` 啟動原版本。

備份完成後，若更新或啟動中斷，更新器會保留回退資訊，並在出錯時嘗試停止本次啟動的容器。先保留畫面與備份，在原目錄的 PowerShell 執行畫面上的回退指令。一般 Git 目錄可使用以下命令。

```powershell
Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\.git\thinkfirst-update-recovery.ps1 -ProjectPath (Get-Location).Path -Rollback
```

回退會核對本機提交、Docker 引擎、資料卷及 `.env`，再切回更新前的本機程式版本並檢查服務。SQLite 持續沿用原卷，備份另行保留。若第一回更新回到 Stage 2，此時可在修正發送後重跑第 2 節的命令，Git 會沿用已建立的倉庫及憑證。回退期間若舊版無法啟動，請保留備份和錯誤訊息，以便確認資料相容性。

日常雙擊 `Start_ThinkFirst_Lab.cmd` 啟動、`Stop_ThinkFirst_Lab.cmd` 停止、`Update_ThinkFirst_Lab.cmd` 接收下一次私人倉庫更新。
