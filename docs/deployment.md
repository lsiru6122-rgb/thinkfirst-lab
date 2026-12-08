# 對外部署規劃

本計畫以教師、隊員及評委可從自己的瀏覽器打開 HTTPS 網站為目標。第二階段保留私人驗收，正式網域、帳號流程與發佈時間由團隊確認。首頁、題庫與 API 可在獨立的 Windows Docker Desktop 或 Linux 主機啟動。基本安裝與匯出方式見 [README](../README.md)。

## 選項與設定

| 選項 | 前端 | API、runner 與儲存 | 適合 |
| --- | --- | --- | --- |
| Vercel + 雲端後端 | 私有 GitHub 匯入，Root Directory 設為 `frontend`，執行 `npm ci`、`npm run build`，輸出 `dist`。使用 `frontend/vercel.json` 支援 SPA 深層連結。 | 雲端 Linux 以 HTTPS 反向代理到 FastAPI。runner 放在不得由網際網路直連的獨立執行主機或受控環境。SQLite 使用持久磁碟，僅單 API 節點寫入。 | 前端和執行端分開更新，需要獨立調整 API 容量。 |
| Docker Compose + HTTPS 代理 | 用 Compose 的 Nginx 提供編譯資產及同源代理。 | 指定持久資料卷，主機入口只公布 HTTPS 代理。正式環境以 `cgroup` 驗收 runner。若部署在獨立執行主機，API 的 runner URL 指向私有連線。 | 早期小型受控展示，想用同一套腳本維護。 |

Vercel 前端只設定公開的 `VITE_API_BASE_URL=https://<api-domain>`。API 的 `THINKFIRST_CORS_ORIGINS` 只列出核准的前端 HTTPS 完整來源。預覽分支依實際需要個別允許。Compose 使用同源，通常保持 CORS 清單空白。模型憑證日後由後端服務的秘密管理器注入。runner 憑證與教師測試憑證同樣只留伺服器，部署後輪替並分開管理。TLS 代理需以可信任設定處理轉送來源，請求身分、速率與負載控制在正式環境統一驗收。

暫定以 Linux amd64/arm64、支援 cgroup v2、seccomp 與 Docker Compose v2 作為後端主機基線。若 API 與 runner 同機作小規模驗收，估 4 vCPU、8 GiB 記憶體與 30–50 GB SSD 起。分開部署可先估 API 2 vCPU／4 GiB、runner 4 vCPU／8 GiB。對外簽核前以實際預期同時使用人數測量 API p95、排隊率、執行延遲及峰值記憶體，再決定規格與副本數。

## 預算範圍

以下為採購規劃值。地區、流量、稅金、方案資格與正式報價由團隊確認。

| 項目 | 預估 |
| --- | --- |
| Vercel 前端 | USD 0–25／月，依團隊資格、用量與方案 |
| 單主機受控 Compose | USD 20–60／月，涵蓋小型 VM 與基本磁碟 |
| 分離後端及執行主機 | 合計 USD 40–105／月，依容量及主機隔離需求 |
| 網域 | USD 10–35／年，依頂級網域與續約價 |
| 額外快照、流量 | 先預留 USD 5–25／月。可先使用平台提供的 TLS 憑證 |

採購前以團隊帳號確認各服務的競賽資格、付款人與取消方式。服務預算與直接存取用的 HTTPS 網址留待正式部署階段確認。

## 上線驗收與維護

- 以具 cgroup v2 委派的 Linux 主機重跑全部隔離測試及獨立人工審查，確認實際 CPU、記憶體、PID、外網、檔案、逾時與清理行為。Docker daemon 只給受控 runner。規劃隔離主機、日誌範圍與故障停用方式。
- 確認正式身分、教師班級權限、跨來源設定、資料同意與刪除流程。目前的 24 小時匿名憑證與教師測試金鑰適用本機驗收。正式登入、班級名單、重設流程和跨副本限流需要驗收。
- 提供入口的身分速率限制、並發配額、代理請求大小、重試及保留容量。確認受限時回傳等待資訊，服務不可用時回 503。需多節點時先調整狀態、共享限流與資料庫方案。
- 啟用後每週檢視錯誤率和未清理容器，定期更新 Linux、Docker、依賴與映像 digest。備份 SQLite 使用一致性快照，驗證可復原後依同意期限清除。日誌遮蔽憑證和原始學生程式。
- 用未登入 Codex 的 Edge、Chrome、Firefox 或 Safari 驗證公開 HTTPS 入口、深層路由、鍵盤操作和學生／教師分流。人工驗收通過後，才提供正式網址給指定人員。
