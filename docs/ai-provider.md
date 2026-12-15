# ThinkFirst Lab AI 供應商接入與隔離回驗

## 選型

首選 Google Gemini 3.5 Flash-Lite（`gemini-3.5-flash-lite`）的免費專案，用於成年團隊成員的封閉展示及公開合成案例回驗。它支援既有的 OpenAI 相容 Chat Completions 和結構化輸出，預設採最低思考等級。同為免費方案的 3.1 Flash-Lite 已排定於 2027-05-07 停止服務。免費額度以該專案在 AI Studio 的實際限制為準。 [模型](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) · [相容接口](https://aistudio.google.com/docs/openai) · [停用公告](https://aistudio.google.com/docs/deprecations) · [專案額度](https://aistudio.google.com/rate-limit)

| 供應商與模型 | 一般 API 費率，每百萬輸入／輸出 token，美元 | 免費額度 | 本案適用性 |
| --- | --- | --- | --- |
| Gemini 3.5 Flash-Lite | 付費方案 $0.30／$2.50 | 免費方案列為 $0，實際配額依專案 | 繁中短句、JSON 和 AST 線索選擇適合低延遲展示。 [官方定價](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) |
| OpenAI GPT-5.4 mini | $0.75／$4.50 | 模型文件未提供 Free tier | 可用於較複雜的程式推理及繁中說明。沿用接口時設定 `max_completion_tokens`。 [官方模型與定價](https://developers.openai.com/api/docs/models/gpt-5.4-mini) |
| DeepSeek Flash | 未快取輸入／輸出，離峰 $0.15／$0.60，尖峰 $0.30／$1.20 | 按帳戶餘額扣款，贈額依帳戶 | 中文程式推理的低價備選。支援 JSON，預設開啟思考模式。 [官方定價](https://api-docs.deepseek.com/quick_start/pricing/) · [JSON](https://api-docs.deepseek.com/guides/json_mode/) |

上述繁中與除錯適用性依官方能力及本專案短提示格式評估。同一組題的實際通過率與延遲須由外部回驗量測。Google 的免費方案可使用輸入與輸出改善產品。回驗只送公開合成題境，應用存取依條款限於成年人。 [Google 服務條款](https://aistudio.google.com/docs/terms)

## 後端連線

`POST /api/sessions/{session_id}/hint` 將指定執行紀錄的 AST 風險代號、行號、公開題意、公開輸入和當階審核提示選項交給供應商。L2 使用沙盒確認的反例輸入。學生原始碼、匿名憑證、預測答案、參考解及隱藏測資留在原本的保護範圍。模型選擇審核過的繁中措辭，後端以 JSON 格式、AST 修復子樹、跨輪與允許文字守門確認後才標為 `source=ai`。逾時、配額錯誤及守門拒絕都維持 `source=rules`。L1～L3 的解鎖繼續由正式的預測驗證及 Redis 狀態控制。 [PRD](PRD.md#6-三階提示與防洩題)

成年試跑站啟用時，僅在該站的後端配置下列值。實際金鑰用本機後端程序的 `THINKFIRST_TUTOR_AI_KEY` 環境變數。外部服務由 API 後端聯絡，程式執行器繼續使用原有隔離。

```dotenv
THINKFIRST_TUTOR_AI_ENABLED=1
THINKFIRST_TUTOR_AI_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
THINKFIRST_TUTOR_AI_MODEL=gemini-3.5-flash-lite
THINKFIRST_TUTOR_AI_TOKEN_FIELD=max_tokens
```

## Windows 單次回驗

在 Google AI Studio 使用未啟用計費、能看到 Free tier 活躍配額的專案，建立一把專用的 Gemini API Key。開啟 Docker Desktop 後執行下方 PowerShell。Git 會建立隔離工作樹，Docker 只建置並短暫啟動後端容器。容器沒有對外開放連接埠或掛載學習資料卷。金鑰只在隱藏提示輸入，內容只傳入一次性後端容器的環境變數。 [建立金鑰](https://aistudio.google.com/api-keys) · [核對專案配額](https://aistudio.google.com/rate-limit)

```powershell
& {
    Set-Location -LiteralPath 'D:\Thinkfirst\thinkfirst-lab' -ErrorAction Stop
    $ref = 'refs/remotes/origin/feature/tutor-provider'
    git fetch --no-tags origin "refs/heads/feature/tutor-provider:$ref"
    if ($LASTEXITCODE -ne 0) { throw '無法取得私人 AI 回驗分支。' }
    $trial = Join-Path $env:TEMP ('thinkfirst-ai-' + [guid]::NewGuid().ToString('N'))
    git worktree add --detach $trial $ref
    if ($LASTEXITCODE -ne 0) { throw '無法建立獨立的 AI 回驗目錄。' }
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File (Join-Path $trial 'scripts\verify-windows-ai.ps1') -ConfirmFreeTier
    if ($LASTEXITCODE -ne 0) { throw '回驗未通過。請保留畫面上的 JSON 摘要。' }
}
```

每個階段最多送出一個公開二分搜尋案例。資料來自題庫及由 AST 解析公開起始碼所得的風險，屬於公開合成案例的供應商驗證。工具不需要啟動學生編輯器、沙盒或 Redis。輸出紀錄顯示模型、主機、階段、分類、延遲及可用的回執雜湊，且會略去提示正文。各階段須取得 `status=passed`、`source=ai`、`guard_result=accepted`。失敗時在該階段停止，直接保留原有的規則備援。回驗完成後，可將三行 JSON 交給團隊留存。

## 實測狀態

2026-12-14，供應商傳輸、三階提示及防洩題定向測試通過 96 項。Cloud 的 Docker 儲存空間不足，該次本機測試略過需要獨立 Redis 的 1 項整合測試。PowerShell 7.4.6 的受控驗證通過三階順序、L2 失敗中止及金鑰還原，沒有在這次測試中連線模型。團隊隨後回報 Windows 免費專案的三階真實回驗均通過。 [正式驗收證據](evidence/final-ai/windows-gemini.md) · [原站啟用](final-ai-release.md)
