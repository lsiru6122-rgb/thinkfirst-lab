# Stage 4 測試證據

2026-12-12 的 Stage 4 應用程式及測試提交為 `a267918`。下表保存當次自動化結果，並連結團隊後續實機紀錄。 [完整 CI 日誌](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/48918847992)

| 環境與項目 | 實際結果 |
| --- | --- |
| GitHub Actions 後端 | Ruff 通過，Pytest 115 項通過，包含真實 Docker、Redis、班級越權、換碼、舊練習歸屬、CSV 及供應商受控 HTTP 測試。 |
| GitHub Actions 前端 | ESLint、TypeScript、Vitest 2 項及 Vite Build 通過。 |
| GitHub Actions 瀏覽器 | Playwright 11 項通過。教師登入及建班、學生執行、查看提示、預測、修復提交、同範圍 CSV 與班級畫面比對均通過。 |
| Linux 本機 SQLite 相容性 | 以 Stage 3 應用程式建立匿名身分與語法錯誤紀錄。Stage 4 兩次啟動後用原憑證讀回相同歷程，仍可用舊版 API 讀取。Compose 核對 3000、SQLite 掛載與原卷名。 |
| Linux 本機 Chromium | 以空白試跑庫建立班級，新增真實語法錯誤事件，檢查匿名題目彙整與 CSV 下載。 |
| 外部模型 | 未配置核准供應商。驗證指令回傳 `pending_configuration` 與 `outbound_request=false`。HTTP 格式、回執、授權及配額錯誤、長度限制和 guard 回退以受控回應驗證。 |
| Windows Stage 4 | 團隊已於 2026-12-14 回報獨立 3004 試跑通過。 [Windows 驗收紀錄](windows-3004.md) |

## 2026-12-14 發布回歸

| 來源 | 實際結果 |
| --- | --- |
| GitHub Actions | `9e9a9a9` 通過 Ruff、119 項 Pytest、2 項 Vitest、11 項 Playwright、前端型別檢查及建置。Pytest 使用 Docker cgroup 沙盒與 Redis，Chromium 驗證教師頁及 CSV 的首答保護。 [CI 日誌](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49245506814) · [瀏覽器產物](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/49245506814/artifacts/16731233299) |
| Cloud 本機 | Ruff、前端 lint、型別檢查、2 項 Vitest、建置通過。Pytest 非 Docker 執行為 108 項通過、1 項 Redis 測試跳過、10 項 Docker 測試交由 CI。一次本機 Docker 嘗試因磁碟空間不足無法建立容器，完整隔離結果以 GitHub Actions 為準。 |
| SQLite 升級與回退 | 在獨立副本由 Stage 3 API 建立匿名身分及紀錄。沿同一資料庫升至 Stage 4、重啟、回到 Stage 3、再次升至 Stage 4。原憑證可讀取既有及新增歷程，班級快照保留，`integrity_check` 和 `foreign_key_check` 通過。 |
| Windows 更新器 | 使用 Linux PowerShell 7.4.6 執行既有更新器回歸，涵蓋本機修改保留、舊映像、備份預檢失敗及備份失敗後復原。Windows 3000 的 Stage 4 原地升級仍待正式版本發布。 |
| 外部 AI | 關閉供應商的單次回驗返回 `pending_configuration` 與 `outbound_request=false`。CI 只驗證受控供應商傳輸和防洩題。 |

[CI 日誌摘錄](final-ci.txt) · [SQLite 升級與回退日誌](migration-rehearsal.txt)

## 迭代紀錄

1. 首輪 ESLint 發現教師錯誤列中的全形空白，已改用一致的項目分隔符號。 [首輪 CI](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/48917908714)
2. 瀏覽器起初在共用的預設班級檢查空報表，其他回歸案例已留下練習紀錄。測試改在新建的獨立班級驗證空報表，並依建立 API 回傳的班級 ID 等候選班完成。 [修正前瀏覽器結果](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/48918216286)

## 實際畫面

原始 Chromium 畫面取自通過的 CI。三位匿名身分為技術驗收使用，其中一位完成練習。畫面中的 1／3、錯誤比例及小樣本抑制均由測試期間寫入的 SQLite 事件計算。 [GitHub 原始驗收附件](https://github.com/lsiru6122-rgb/thinkfirst-lab/actions/runs/48918847992/artifacts/16593006079)

![CI 技術驗收班的教師統計與匿名明細](teacher-ci.png)
