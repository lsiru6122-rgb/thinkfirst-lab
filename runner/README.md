# 隔離執行器

FastAPI 將固定題目 ID、Python 程式、執行模式與追蹤測資 ID 送到私有 broker。Broker 使用固定映像與引數啟動子容器。網站服務與學生容器均隔離於 Docker socket 和伺服器憑證之外。

| 模式 | 用途 | 啟用條件 |
| --- | --- | --- |
| `cgroup` | 預設。Windows Docker Desktop 與具 cgroup v2 的 Linux 開發主機。 | 在子容器讀取實際 `cpu.max`、`memory.max`、`memory.swap.max`、`pids.max`。同時通過下列共通隔離檢查。 |
| `process` | 單使用者本機驗收。適用於缺少 Docker cgroup 委派的這台 Cloud。 | 驗證單一非 root 程序、硬資源上限、禁止建立子程序，以及網路和檔案系統限制。並發固定為 1。 |

兩模式均使用獨立容器、唯讀根檔案系統、無網路、無主機掛載、移除 capabilities、`no-new-privileges` 與 seccomp。第二層 seccomp 在載入 Python 教學工具後關閉檔案開啟、網路 socket、子程序和其他不需要的系統呼叫。每組測資最多 2 CPU 秒、128 MiB 虛擬記憶體與 16 KiB 標準輸出。Broker 有外層時間限制、64 KiB 訊息上限，並會在完成或中止後移除容器。正式環境的額外 cgroup 限額為半顆 CPU、128 MiB、無 swap 與 32 PID。

啟動時使用固定探測程式確認限制。探測失敗時 broker 結束，API 以 503 回應。隱藏測資逐案執行。子容器收到一組參數，預期值與參考解除錯資料留在伺服器。公開回應只附公開結果與隱藏測資的總體計數。

```sh
docker compose build sandbox
python3.11 -m runner.broker --check
```

在 Cloud 驗收本機模式可用 `THINKFIRST_RUNNER_PROFILE=process python3.11 -m runner.broker --check`。此模式使用 CPU 時間上限，cgroup 的半顆 CPU 速率配額須在具委派能力的主機另驗收。容器與宿主共用 Linux 核心，正式對外開放前仍須獨立安全驗證。完整流程與驗收證據見 [第二階段測試](../docs/phase-2-tests.md)。
