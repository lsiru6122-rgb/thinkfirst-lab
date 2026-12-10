# 在自己的 Windows 電腦執行

開始前預留約 10 GB 磁碟空間，並準備可下載 Docker 映像的網路。首次安裝通常比重新啟動更久。

## 1. 準備軟體

- 安裝 Docker Desktop for Windows。依安裝精靈使用 WSL 2。如果安裝程式要求啟用 WSL 或重新開機，完成後再繼續。啟動 Docker Desktop，等待引擎就緒，並確認使用 Linux 容器。 [官方安裝步驟](https://docs.docker.com/desktop/setup/install/windows-install/)
- 使用已安裝的 Chrome 或 Edge。一般驗收會由 Docker 安裝前後端依賴。若要把完整 Git 歷史還原成可提交的專案，再安裝 Git for Windows。 [Git for Windows](https://git-scm.com/install/windows)

## 2. 由階段 ZIP 還原備份

日常安裝及更新由私人 GitHub 倉庫取得。需要從階段備份還原程式時，在檔案總管右鍵點 `ThinkFirst_Lab_Stage2.1.zip`，選 **全部解壓縮**。打開解壓後的 `thinkfirst-lab`。專案資料夾中應看見 `README.md`、`docker-compose.yml`、`Start_ThinkFirst_Lab.cmd`、`Stop_ThinkFirst_Lab.cmd` 和 `scripts` 資料夾。已有第二階段資料時，請依下方的更新步驟操作。 [Windows Git 增量更新](windows-update.md)

在團隊私人 GitHub Release 下載 ZIP 和校驗檔後，在下載資料夾開啟 PowerShell 核對 SHA-256。對確認可信的 ZIP，在檔案總管右鍵選 **內容 → 解除封鎖 → 套用**，也可用下列指令解除這一個檔案的下載標記，再解壓縮。

```powershell
$zip = '.\ThinkFirst_Lab_Stage2.1.zip'
$expected = ((Get-Content -LiteralPath "$zip.sha256" -TotalCount 1) -split '\s+')[0]
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) {
    throw 'ZIP 校驗失敗，請重新下載並比對。'
}
Unblock-File -LiteralPath $zip
```

若已解壓且仍有 PowerShell 的下載封鎖提示，在專案目錄對已核驗的兩個腳本解除封鎖即可。啟停入口會使用程序層級的 `RemoteSigned`，請維持系統與帳號原有的執行原則。受學校管理的裝置請依管理員允許的方式處理。 [PowerShell Unblock-File](https://learn.microsoft.com/powershell/module/microsoft.powershell.utility/unblock-file)

```powershell
Unblock-File -LiteralPath '.\scripts\start-windows.ps1', '.\scripts\stop-windows.ps1'
```

## 3. 設定與啟動

1. 開著 Docker Desktop，雙擊 **Start_ThinkFirst_Lab.cmd**。
2. 首次執行會從 `.env.example` 建立 `.env`，並生成此電腦專用的 runner 憑證。一般情況直接採用這份本機設定。
3. 腳本依序建置隔離映像、啟動 Docker Compose 服務並等候健康檢查，完成後會開啟預設瀏覽器。
4. 若瀏覽器未自動開啟，請在這台 Windows 電腦的 Chrome 或 Edge 開啟 `http://127.0.0.1:3000/`。選 **二分搜尋**，按 **執行**，即可查看原始程式的公開測資結果。

需要改連接埠時，用記事本開啟專案中的 `.env`，例如把 `THINKFIRST_WEB_PORT=3000` 改成 `THINKFIRST_WEB_PORT=3001`。儲存後停止、重新啟動，再改用 `http://127.0.0.1:3001/`。請保留 `THINKFIRST_BIND_ADDRESS=127.0.0.1`，讓目前的驗收網站只供本機使用。`.env` 留在自己的電腦，團隊共用 `.env.example`。

## 4. 停止與重新啟動

雙擊 **Stop_ThinkFirst_Lab.cmd** 停止容器，再雙擊 **Start_ThinkFirst_Lab.cmd** 重啟。使用同一個 Docker 引擎及 Compose 專案會接回既有資料卷。使用同一個 Chrome 或 Edge 設定檔和完整網址（例如 `http://127.0.0.1:3000/`），會接回該瀏覽器的匿名身分。`localhost`、`127.0.0.1`、不同連接埠和不同瀏覽器設定檔各自保存瀏覽器憑證。

也可在專案資料夾的檔案總管地址列輸入 `powershell`，按 Enter 後使用下列指令。要從命令列驗收且避免開新瀏覽器，可在啟動指令末尾加上 `-NoBrowser`。

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start-windows.ps1
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\stop-windows.ps1
```

## 5. 常見問題

| 顯示情況 | 排除方式 |
| --- | --- |
| 找不到 `docker` | 完成 Docker Desktop 安裝，重新開啟檔案總管或 PowerShell 再試。 |
| Docker 尚未執行，或選錯容器 | 啟動 Docker Desktop，等引擎就緒。從 Docker Desktop 選單切換到 Linux 容器後重試。 |
| 找不到 Compose 設定 | 回到同時包含啟動檔與 `docker-compose.yml` 的專案資料夾。若目前在 ZIP 預覽視窗，先全部解壓縮。 |
| 連接埠已被占用 | 在 `.env` 使用其他可用的本機連接埠，停止及重啟之後按新位址開啟。 |
| 首次下載或建置失敗 | 確認網路、Docker 可用磁碟空間與學校代理設定。若公司或學校需要代理憑證，請依其 Docker Desktop 說明設定可信 CA。 |
| 網頁顯示 503 或 runner 未就緒 | 在專案資料夾執行 `docker compose ps` 與 `docker compose logs runner --tail 30`。預設 runner 需要 WSL 2／Linux 容器的 cgroup v2 資源控制。交由隊員從日誌檢查隔離驗收，必要時換到具備該能力的主機。 |
| 關掉 PowerShell 或瀏覽器，網站還在執行 | 使用 **Stop_ThinkFirst_Lab.cmd**，或執行 `docker compose stop`。 |

Docker 第一次啟動時會建立 SQLite。後續啟動會重用同一個資料卷和已存在的表。ZIP 附的是表結構與程式，學習紀錄保存在安裝時使用的 Docker 引擎內。

## 6. 從第二階段安全更新

1. 保留原來做練習的瀏覽器分頁。若曾關閉，可先試用瀏覽器的 **重新開啟關閉的分頁**，確認是否還能在原網址看到紀錄。
2. 在原專案目錄完成一次 Git 關聯，之後以 **Update_ThinkFirst_Lab.cmd** 從私人倉庫增量更新。Release ZIP 供階段備份。 [Git 初始化、更新與回退](windows-update.md)
3. 在原分頁按 **Ctrl+R**，然後開啟 **學習歷程**。如果原分頁還有舊版憑證，且伺服器保有對應雜湊，更新版會沿用該身分。
4. 先確認原三筆紀錄，再測試新執行及提交。依序重新整理、完全關閉並重開同一個瀏覽器設定檔、停止並啟動網站，最後完整退出並重開 Docker Desktop 後再啟動網站。每次都用同一個網址核對紀錄。使用另一個瀏覽器設定檔檢查學習歷程隔離。

### 確認和備份既有 Docker 資料卷

以下指令請在原專案的 PowerShell 執行。這是手動備份流程，會先確認資料卷及獨立備份工具，再停止服務，以唯讀方式匯出 SQLite 資料目錄。由 Git 更新時，更新器會另行驗證 SQLite 還原結果。備份可能含匿名紀錄及憑證雜湊，請留在團隊的受控儲存位置。 [Windows Git 增量更新](windows-update.md#3-日常更新)

```powershell
$api = docker compose ps --all --quiet api
if ($LASTEXITCODE -ne 0 -or -not $api) { throw '找不到原本的 API 容器，請先確認舊資料卷。' }
$mounts = docker inspect --format '{{json .Mounts}}' $api | ConvertFrom-Json
$volume = ($mounts | Where-Object { $_.Type -eq 'volume' -and $_.Destination -eq '/var/lib/thinkfirst' }).Name
if ($LASTEXITCODE -ne 0 -or -not $volume) { throw '找不到 API 的 SQLite 資料卷。' }
docker volume inspect --format '{{.Name}}' $volume
if ($LASTEXITCODE -ne 0) { throw '找不到原資料卷。' }
$reference = 'python:3.11-slim-bookworm'
$cached = docker image ls --quiet $reference
if ($LASTEXITCODE -ne 0) { throw '無法檢查備份映像。' }
if (-not $cached) {
    docker pull $reference
    if ($LASTEXITCODE -ne 0) { throw '無法下載備份映像。' }
}
$image = docker image inspect --format '{{.Id}}' $reference
if ($LASTEXITCODE -ne 0 -or $image -notmatch '^sha256:[0-9a-f]{64}$') { throw '無法解析備份映像。' }
$backup = Join-Path (Split-Path -Parent $PWD.Path) ('thinkfirst-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backup -ErrorAction Stop
docker run --rm --pull=never --network none --entrypoint /bin/sh `
    --mount "type=bind,source=$backup,target=/backup" `
    $image -ec 'tar --version && touch /backup/.write-test && rm /backup/.write-test'
if ($LASTEXITCODE -ne 0) { throw '備份工具或備份目錄無法使用。' }
docker compose stop
if ($LASTEXITCODE -ne 0) { throw '請先確認容器已停止。' }
docker run --rm --pull=never --network none --user 0 --entrypoint /bin/tar `
    --mount "type=volume,source=$volume,target=/learning,readonly,volume-nocopy" `
    --mount "type=bind,source=$backup,target=/backup" `
    $image -czf /backup/learning.tar.gz -C /learning .
if ($LASTEXITCODE -ne 0) { throw '備份未完成，請先檢查 Docker 訊息。' }
Get-FileHash -LiteralPath (Join-Path $backup 'learning.tar.gz') -Algorithm SHA256
```

### 舊紀錄仍未顯示時

- 先確認原網址及 Chrome 或 Edge 設定檔。在第一次遷移前，以仍持有舊憑證的分頁開啟更新版。若新版已在同一設定檔建立另一個匿名身分，舊分頁只會使用自己的原憑證，兩份歷程各自保留。請保留原分頁，直到核對完成。
- Compose 預設以專案名稱建立 `<專案名稱>_learning`。執行 `docker volume ls --filter label=com.docker.compose.volume=learning` 可查找卷名。若歷程顯示「請先建立登入階段」，請先確認原卷的 Compose 標籤與 Docker 引擎，再開始新練習。確認原服務已停止後，可回原目錄啟動，或在新目錄的 `.env` 以 `COMPOSE_PROJECT_NAME` 指向已核實的舊專案名稱，再核對 API 的掛載。例行更新使用 **Stop** 保留資料卷。`docker compose down -v`、刪除 volume 或 Docker Desktop 恢復原廠設定會移除資料。
- 若舊版分頁憑證已遺失，或舊版已清除資料庫中的對應雜湊，更新版無法驗證紀錄屬於哪位匿名使用者。請保留原卷與備份供團隊檢查。不同 Docker 引擎和原生啟動的 `.data/` 各有自己的資料，切換前應先確認資料來源。
