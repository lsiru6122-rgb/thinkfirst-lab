# Windows Gemini 真實回驗

團隊在發布委託中回報 Windows 一次性後端容器的三階公開二分搜尋案例均通過。供應商為 Google Gemini Free tier，模型為 `gemini-3.5-flash-lite`，傳輸為 `live_https`。三個呼叫均送至供應商並通過防洩題守門。回驗工具與輸入範圍見交付說明。 [回驗工具](../../ai-provider.md#windows-單次回驗)

| 階段 | status | source | guard_result | outbound_request | 耗時 | receipt_sha256 |
| --- | --- | --- | --- | --- | ---: | --- |
| L1 | passed | ai | accepted | true | 1,487 ms | 待補原始回執 |
| L2 | passed | ai | accepted | true | 1,049 ms | 待補原始回執 |
| L3 | passed | ai | accepted | true | 1,020 ms | 待補原始回執 |

樣本為三次呼叫，成功 3/3（100%）。三次算術平均為 1,185.3 ms。此數據量測的是公開合成案例的回驗，適用於該次試跑的回應表現。成效統計與學習資料應另按實際研究設計及樣本衡量。

## 證據來源

數字來自專案委託人回報的 Windows PowerShell 結果。發布時收到文字結果，原始截圖與各階段 `receipt_sha256` 字串待補。這三個欄位以原始輸出補錄。回執欄位是供應商請求識別碼的 SHA-256，和 Release 封存檔的 SHA-256 各有用途。
