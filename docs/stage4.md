# Stage 4 教師端及驗收

教師登入沿用 `THINKFIRST_TEACHER_KEY`。教師診斷支援建班、改名、換發加入碼、匿名班級分析與 CSV。學生可在題庫的「班級練習」輸入加入碼，已開始的練習仍歸原班。新增的統計表不需要改動原資料卷或瀏覽器憑證。 [開發計畫](stage4-plan.md) · [資料決策](adr/0003-class-reporting.md)

## Windows 隔離試跑

在新的 Windows PowerShell 視窗操作。以下指令在既有 Git 倉庫旁建立試跑用 worktree。請先啟動 Docker Desktop。

```powershell
$source = 'D:\Thinkfirst\thinkfirst-lab'
$trial = 'D:\Thinkfirst\thinkfirst-lab-stage4'
if (Test-Path -LiteralPath $trial) { throw '試跑目錄已存在，請先確認其內容。' }
git -C $source fetch origin feature/stage4-teacher
if ($LASTEXITCODE -ne 0) { throw '無法取得 Stage 4 審查分支。' }
git -C $source worktree add --detach $trial FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw '無法建立試跑目錄。' }
Set-Location -LiteralPath $trial
Copy-Item -LiteralPath .env.example -Destination .env
notepad .env
```

在試跑目錄的 `.env` 設定 `THINKFIRST_WEB_PORT=3004`、`THINKFIRST_SANDBOX_IMAGE=thinkfirst-sandbox:stage4-review`，並新增 `COMPOSE_PROJECT_NAME=thinkfirst-lab-stage4`。以密碼管理工具產生至少 32 字元的教師金鑰，填入 `THINKFIRST_TEACHER_KEY`。儲存後執行下列指令。首次啟動會替這個獨立專案生成自己的 runner 憑證。

```powershell
$env:COMPOSE_PROJECT_NAME = 'thinkfirst-lab-stage4'
$env:THINKFIRST_WEB_PORT = '3004'
$env:THINKFIRST_SANDBOX_IMAGE = 'thinkfirst-sandbox:stage4-review'
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start-windows.ps1 -NoBrowser
docker compose ps
```

1. 打開教師端，登入後確認空狀態。建立一個技術驗收班並保留畫面上的加入碼。[3004 教師端](http://127.0.0.1:3004/teacher)
2. 使用三個獨立瀏覽器設定檔，分別在題庫匿名加入並建立新練習。其中一人完成二分搜尋、提示、預測與 8／8 提交。其餘依實際操作留下練習事件。每個設定檔的歷程應屬於自己的匿名身分。
3. 回到教師端以班級、題目、日期重新載入報表。逐筆核對完成率分母、最高提示階、首次錯誤及可顯示的指數。下載 CSV，比對同一範圍。切換空班或少於三人的範圍，確認明細抑制。試跑紀錄只由試跑資料卷保管。
4. 換發班級加入碼，確認舊碼無效。學生回預設班後另開練習，原班的既有紀錄仍可查詢。停止時在試跑目錄執行 `docker compose --project-name thinkfirst-lab-stage4 stop`。同儕審查與試跑通過後，再依原本的 3000 增量更新流程。[原站更新與回退](windows-update.md)

## 外部 AI 接入與實測

規則備援是預設模式。團隊核准供應商、模型、配額與競賽資安後，才在試跑站的 `.env` 設定 `THINKFIRST_TUTOR_AI_ENABLED=1`、`THINKFIRST_TUTOR_AI_URL`、`THINKFIRST_TUTOR_AI_MODEL` 及 `THINKFIRST_TUTOR_AI_KEY`。URL 是供應商的 OpenAI 相容 HTTPS `/chat/completions` 路徑。若服務要求 `max_completion_tokens`，以 `THINKFIRST_TUTOR_AI_TOKEN_FIELD` 指定。金鑰由試跑站 API 或 CI 密鑰保管。

重新建立試跑站 `api` 後，可在試跑目錄單次明確執行下列驗證。它送出一個公開題目題境及可用提示措辭，回傳供應商主機、模型、耗時、回執指紋及 guard 結果。

```powershell
docker compose up -d --wait api
docker compose exec -T api .venv/bin/python -m app.verify_tutor_provider --live
```

只有真實 HTTPS 回應且通過 guard，才會輸出 `status=passed` 和 `source=ai`。guard 拒絕會標示 `guard_fallback`，配置缺少會標示 `pending_configuration`。隔離沙盒及 Redis 仍由正常試跑流程驗收。團隊回報目前暫無核准的供應商或配額，真實呼叫結果待驗。

## 驗收證據

Cloud 本機已執行 Ruff、Compose 設定檢查與 Pytest。非 Docker 測試結果為 104 項通過，其中 Redis 整合另有 1 項因本機未啟用測試伺服器而跳過，10 項 Docker 測試交由 CI。供應商 CLI 在停用設定時回傳 `pending_configuration` 及 `outbound_request=false`。HTTP 封包、配額拒絕與 guard 回退由受控測試驗證。

初次 GitHub Actions 通過 115 項 Pytest、2 項 Vitest 與 11 項 Playwright。瀏覽器測試建立「CI 技術驗收班」，透過真實執行、提示及提交事件核對教師頁與 CSV。三個測試用匿名身分屬於自動化技術場景。

2026-12-14，團隊回報 Windows 3004 的班級統計、日期篩選、三人隱私門檻、CSV 及 Docker 重啟後資料保留均通過。本輪新增首答隱私門檻回歸，GitHub Actions 通過 119 項 Pytest、2 項 Vitest 與 11 項 Playwright。 [Windows 實機紀錄](evidence/stage4/windows-3004.md) · [測試證據](evidence/stage4/test-results.md) · [原站交付與回退](stage4-release.md)
