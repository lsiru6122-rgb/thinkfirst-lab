# 對外部署規劃

目標是讓教師、隊員和評委從自己的瀏覽器使用獨立 HTTPS 網址。第二階段交付採本機與私人驗收。下列域名、規格和費用供簽核，runner 的上線前驗收另列於本頁。 [第二階段交付](stage2-handoff.md)

## 正式拓撲

| 元件 | 部署方式 | 對外界線 |
| --- | --- | --- |
| React 前端 | Vercel 或 Cloudflare Pages，根目錄設為 `frontend`，以 `npm ci`、`npm run build` 產生 `dist`，設定 SPA 深層路由 fallback。亦可沿用 Compose Nginx。 | 以 `https://lab.example.org` 為示例。靜態部署只讀公開的 `VITE_API_BASE_URL`。 |
| FastAPI | 具固定版本與健康檢查的 API 容器。由 Caddy 或 Nginx 接 HTTPS。分離前端時可用 `https://api.lab.example.org`，同站通過反向代理轉送 `/api`。 | 設定登入、學生與教師角色、資源擁有權及速率／並發限制。跨網域時只在 `THINKFIRST_CORS_ORIGINS` 放確定的 HTTPS 來源，限制方法與驗證標頭。 |
| Docker runner | 獨立 Linux VM，支援 cgroup v2、seccomp 與 Docker。API 透過私有子網連 broker，搭配獨立服務憑證，跨主機使用受驗證的 TLS。Docker socket 侷限在執行主機的 broker。 | runner 沒有公開埠。每組測資都進入隔離容器，驗證 CPU、記憶體、PID、網路、檔案、輸出、超時與清理。正式驗收採 `cgroup`。 |
| Redis | 第三階段在 API 所在的私有資料網段啟動受支援版本，或以支援 TLS、ACL、TTL、原子操作與鎖定機制的受管服務替代。驗證選定服務的指令、私有連線與備援能力。 | 儲存提示階段、預測解鎖的短期鎖、TTL 和共享限流。使用專用帳號、最小 ACL 與加密連線。Redis 中斷時依規格暫停推進，正式成績留在持久資料庫。 [Redis 安全性](https://redis.io/docs/latest/operate/oss_and_stack/management/security/) |
| 持久資料庫 | 現有 SQLite 以持久資料卷供單一 API 節點測試。正式多使用者或多 API 副本，先在第三階段完成 PostgreSQL schema、遷移與交易測試，再部署私有 VM 或有私有連線的受管 PostgreSQL。 | 用專用資料庫帳號、加密備份與復原演練。連線僅開放給 API 與維護者。SQLite 備份以一致性快照處理，遷移後核對測資紀錄和提交數。 [PostgreSQL 備份](https://www.postgresql.org/docs/current/backup.html) |
| AI API | 第三階段以符合競賽規範的供應商提供導師功能，API 端呼叫，配置超時、token 數量、費率與日／月預算上限。可先使用已審查的規則備援。 | 金鑰存於後端秘密管理，依允許清單連模型服務。提示資料最小化，回覆在送達瀏覽器前通過防洩題與內容檢查。 [API 官方定價入口](https://openai.com/api/pricing/) |

DNS 指向確定的前端或 HTTPS 入口，使用平台管理的 TLS 或驗證可續約的憑證，同步核對 HTTPS 強制轉址。域名及帳號均由團隊持有。網站應在未登入 Codex 的 Chrome 或 Edge 直接打開並登入產品。以下規劃中的網域是配置示例。

## 免費及低成本選項

下列為初步容量與預算假設。雲端服務實際費用取決於地區、方案資格、稅、流量、資料保留及折扣。免費方案條件與官方入口以 2026-12-08 核對，採購時再核對實際報價。

| 選項 | 內容 | 規劃費用 |
| --- | --- | --- |
| 免費公開展示、私下驗收 | 免費靜態前端與作品說明。保留由成員控制的本機 Docker 驗收，不從展示頁暴露執行端。Cloudflare Pages Free 可先評估。Vercel Hobby 另核對使用資格與團隊協作需求。 [Cloudflare Pages 限額](https://developers.cloudflare.com/pages/platform/limits/) [Vercel Hobby](https://vercel.com/docs/plans/hobby) | 靜態頁預留 USD 0／月，若使用平台子網域可先免自行購買域名。 |
| 免費額度或學生點數 | 有資源委派權限的 Linux VM 可作受控試驗。免費或試用方案須先查明 cgroup、可用核心、RAM、維護政策、逾量計費和關機／回收條件。一般 serverless 前端及免費 Web/FaaS 服務無法承擔隔離執行主機的責任。 | 額度足夠時可接近 USD 0。預算不依賴額度永久存在。 |
| 低成本分離部署 | 免費前端。API 與 Redis 先估 2 vCPU、4 GiB RAM、20–30 GB 磁碟，runner 先估 4 vCPU、8 GiB、30–50 GB SSD。可將小型 PostgreSQL 與 API 共用主機，保留獨立帳號／網路與備份。適合少量評審、助教及學生的限流使用。 | 主機、快照及流量先估 USD 35–95／月。受管 Redis／資料庫再依用量加 USD 10–40／月。以雲商實際方案估價。 [Hetzner Cloud 公開規格](https://www.hetzner.com/cloud/) |
| 低成本單機受控展示 | API、Redis／SQLite 和 runner 可先用 4 vCPU、8 GiB、30–50 GB SSD 私下驗收。若分離執行主機前有公開需求，先保留靜態展示。 | 試驗 VM 預留 USD 20–60／月，依區域、磁碟與備份而定。 |
| DNS 與模型用量 | 直接使用核准平台子網域或另購域名。憑證可選支援自動續約的免費方案。AI 成本依實際受審的模型單價和輸入／輸出量計算。 | 域名先估 USD 10–35／年。模型預算先保留 USD 5–20／月作測試上限，依實測調整。 |

模型費用以每月輸入 token 數與輸出 token 數乘各自單價，再加計重試和其他用量。舉例，1,000 次提示，每次 2,000 輸入與 400 輸出 tokens，約為 200 萬輸入與 40 萬輸出 tokens。這是預算情境，費率以核准模型的當期公告代入。觸及成本上限時切換規則備援並告知使用者。

## 上線簽核及維護

1. 選定主機後先在與正式環境隔離的 staging 實測 cgroup 配額、逾時清理、資料隔離與 Docker 逃逸防護，交獨立安全審查。正式環境具備立即停用執行端、保留日誌與緊急回收工作的方式。
2. 驗證正式登入、學生資料可見性、教師權限、跨來源名單與金鑰輪替。重新驗證提交限流、隱藏測資界線、Redis 故障時的行為及模型備援。
3. 依評審人數和預期同時在線量實測 API 延遲、runner 排隊、超時率與 SQLite／PostgreSQL 交易。估算每次執行與備份資源，確認預算、付費人、DNS、維護負責者及回復方案後，再向團隊請示購買或上線。
4. 上線後每週檢查錯誤率、佇列、CPU／RAM、容器及費用。每月更新依賴和受支持的基礎映像，追蹤安全更新。每天備份需保留的資料，定期演練恢復。依團隊資料保留政策清理紀錄。日誌避免原始學生程式與憑證。
5. 讓評委、指導老師及隊員在自己的裝置核對正式 HTTPS 入口、深層路由、登入和驗收題。採購、公開入口與執行服務開放由團隊共同確認。
