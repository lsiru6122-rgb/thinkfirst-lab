# 在自己的 Windows 電腦執行

開始前預留約 10 GB 磁碟空間，並準備可下載 Docker 映像的網路。首次安裝通常比重新啟動更久。

## 1. 準備軟體

- 安裝 Docker Desktop for Windows。依安裝精靈使用 WSL 2。如果安裝程式要求啟用 WSL 或重新開機，完成後再繼續。啟動 Docker Desktop，等待引擎就緒，並確認使用 Linux 容器。 [官方安裝步驟](https://docs.docker.com/desktop/setup/install/windows-install/)
- 使用已安裝的 Chrome 或 Edge。一般驗收會由 Docker 安裝前後端依賴。若要把完整 Git 歷史還原成可提交的專案，再安裝 Git for Windows。 [Git for Windows](https://git-scm.com/install/windows)

## 2. 解壓並打開專案

在檔案總管右鍵點 `ThinkFirst_Lab_Stage2.zip`，選 **全部解壓縮**。打開解壓後的 `thinkfirst-lab`。專案資料夾中應看見 `README.md`、`docker-compose.yml`、`Start_ThinkFirst_Lab.cmd`、`Stop_ThinkFirst_Lab.cmd` 和 `scripts` 資料夾。

如果 Windows 把由網路下載的腳本標記為受限，先確認檔案來自團隊並核對交付的 SHA-256。可由團隊私有 GitHub 倉庫複製可信版本，或在確認 ZIP 後，於檔案內容使用 Windows 提供的單檔解除封鎖，再重新解壓縮。若學校電腦由管理員管控，請採用獲准的操作方式。

可在下載資料夾開啟 PowerShell，計算 ZIP 的 SHA-256，並和交付的 `ThinkFirst_Lab_Stage2.zip.sha256` 核對。

```powershell
Get-FileHash .\ThinkFirst_Lab_Stage2.zip -Algorithm SHA256
```

## 3. 設定與啟動

1. 開著 Docker Desktop，雙擊 **Start_ThinkFirst_Lab.cmd**。
2. 首次執行會從 `.env.example` 建立 `.env`，並生成此電腦專用的 runner 憑證。一般情況直接採用這份本機設定。
3. 腳本依序建置隔離映像、啟動 Docker Compose 服務並等候健康檢查，完成後會開啟預設瀏覽器。
4. 若瀏覽器未自動開啟，請在這台 Windows 電腦的 Chrome 或 Edge 開啟 `http://127.0.0.1:3000/`。選 **二分搜尋**，按 **執行**，即可查看原始程式的公開測資結果。

需要改連接埠時，用記事本開啟專案中的 `.env`，例如把 `THINKFIRST_WEB_PORT=3000` 改成 `THINKFIRST_WEB_PORT=3001`。儲存後停止、重新啟動，再改用 `http://127.0.0.1:3001/`。請保留 `THINKFIRST_BIND_ADDRESS=127.0.0.1`，讓目前的驗收網站只供本機使用。`.env` 留在自己的電腦，團隊共用 `.env.example`。

## 4. 停止與重新啟動

雙擊 **Stop_ThinkFirst_Lab.cmd** 停止容器。再次雙擊 **Start_ThinkFirst_Lab.cmd** 可重啟。Docker 的學習資料卷會保留，同一台電腦使用同一個專案資料夾即可接回原資料。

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

Docker 啟動時會在本機初始化 SQLite。ZIP 附的是表結構與程式，`.env`、憑證與學習紀錄由本機重新生成。
