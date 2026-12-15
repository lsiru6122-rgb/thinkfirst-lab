# 開源元件與授權清單

下列版本取自實際安裝、容器或建置設定。應用使用其公開 API 與執行介面。修改範圍是專案的整合程式、題庫、AST 規則、測試與容器配置。完整 npm 與 Python 依賴版本及來源依 [npm lockfile](../frontend/package-lock.json) 與 [Python lockfile](../backend/uv.lock)。

| 元件 | 版本 | 宣告授權 | 用途與來源 |
| --- | --- | --- | --- |
| React、React Router | 18.3.1、7.18.7 | MIT | 視圖及路由。 [React](https://github.com/facebook/react) · [React Router](https://github.com/remix-run/react-router) |
| TypeScript、Vite | 5.9.3、7.3.8 | Apache-2.0、MIT | 型別與前端建置。 [TypeScript](https://github.com/microsoft/TypeScript) · [Vite](https://github.com/vitejs/vite) |
| Monaco Editor | 0.58.0 | MIT | Python 編輯器，專案自行配置標記、追蹤行及鍵盤。 [Monaco](https://github.com/microsoft/monaco-editor) |
| Lucide React、Noto Sans TC | 0.577.0、Fontsource 5.3.2 | ISC、OFL-1.1 | 介面圖示與繁體中文字型。 [Lucide](https://github.com/lucide-icons/lucide) · [Fontsource](https://fontsource.org/fonts/noto-sans-tc) |
| FastAPI、Pydantic | 0.165.2、2.14.4 | MIT | API 與驗證。 [FastAPI](https://github.com/fastapi/fastapi) · [Pydantic](https://github.com/pydantic/pydantic) |
| Uvicorn、Starlette、HTTPX、python-dotenv | 0.56.0、1.10.0、0.29.0、1.2.4 | BSD-3-Clause | ASGI、HTTP 客戶端及環境變數。 [Uvicorn](https://github.com/encode/uvicorn) · [Starlette](https://github.com/Kludex/starlette) · [HTTPX](https://github.com/encode/httpx) · [python-dotenv](https://github.com/theskumar/python-dotenv) |
| CPython、SQLite | Python 3.11.18，SQLite 3.40.1（API 容器） | PSF、Public Domain | AST、追蹤及匿名事件。 [Python](https://docs.python.org/3/license.html) · [SQLite](https://sqlite.org/copyright.html) |
| Redis、redis-py | 7.2.17、6.4.0 | BSD-3-Clause、MIT | 原子鎖階及冷卻狀態。整合使用 Redis Lua 及公開客戶端 API。 [Redis](https://github.com/redis/redis/tree/7.2.17) · [redis-py](https://github.com/redis/redis-py/tree/v6.4.0) |
| Docker Engine、Compose | 29.9.2、v2.40.3 | Apache-2.0 | 容器及本機服務。Docker Desktop 另有其使用條款。 [Moby](https://github.com/moby/moby) · [Compose](https://github.com/docker/compose) |
| libseccomp、Nginx | 2.5.4-1+deb12u1、1.28.3（Alpine） | LGPL-2.1、BSD-2-Clause | 第二層 Linux 過濾及同源代理。 [libseccomp](https://github.com/seccomp/libseccomp) · [Nginx](https://nginx.org/LICENSE) |
| pytest、Ruff、ESLint、Vitest、Playwright | 9.2.0、0.17.6、10.16.0、4.1.12、1.65.2 | MIT、MIT、MIT、MIT、Apache-2.0 | 自動化測試及檢查。 [pytest](https://github.com/pytest-dev/pytest) · [Ruff](https://github.com/astral-sh/ruff) · [ESLint](https://github.com/eslint/eslint) · [Vitest](https://github.com/vitest-dev/vitest) · [Playwright](https://github.com/microsoft/playwright) |
| coverage.py | 7.18.0 | Apache-2.0 | 開發依賴，量測 Python 行與分支覆蓋率。 [coverage.py](https://coverage.readthedocs.io/) · [版本鎖定](../backend/uv.lock) |
| uv、Node.js | 0.13.9、24.22.3 | MIT 或 Apache-2.0、MIT（含個別第三方授權） | 管理及建置。 [uv](https://github.com/astral-sh/uv) · [Node.js](https://github.com/nodejs/node) |

本專案使用 Codex 輔助開發，在 Cloud 與 CI 執行工具與測試。Gemini 是 Google 提供的外部 API，使用既有 httpx 連線。Windows 成人團隊展示可依最終版部署說明啟用，預設設定沿用本機規則。 [Gemini API 條款](https://aistudio.google.com/docs/terms) · [部署說明](final-ai-release.md)附件包含競賽合規要求，正式 2027 規章、服務適用性、Docker Desktop 用途條款與正式部署許可清單須由團隊以主辦方與供應商當時公布的條款核對。發佈前應保留映像 digest、完整 SBOM 與第三方授權聲明。
