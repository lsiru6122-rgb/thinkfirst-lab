import json
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic

import httpx


class ProviderFailure(Exception):
    pass


@dataclass(frozen=True)
class ProviderReply:
    wording: object
    elapsed_ms: int
    receipt_hash: str | None


class TutorProvider:
    def __init__(self, url: str, model: str, key: str, token_field: str = "max_tokens", *, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.model = model
        self.key = key
        self.token_field = token_field
        self.transport = transport

    def generate(self, context: dict) -> object:
        return self.generate_with_receipt(context).wording

    def generate_with_receipt(self, context: dict) -> ProviderReply:
        messages = [
            {"role": "system", "content": (
                "你是繁體中文除錯導師。依目前階段、候選風險與公開輸入，"
                "選擇最能讓學生自行推演的一個 question_choices 完整句子，"
                "從 explanation_steps 依序選擇句子並用換行相隔，原樣使用 prediction_prompt。"
                "只傳回 JSON，欄位為 question、explanation、prediction_prompt。"
                "內容只有推演提問和提示，禁止程式碼、修復指令、預測答案及測資洩露。"
            )},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
        ]
        try:
            start = monotonic()
            with httpx.Client(timeout=httpx.Timeout(3, connect=2), trust_env=False, transport=self.transport) as client:
                with client.stream(
                    "POST", self.url, headers={"Authorization": f"Bearer {self.key}"},
                    json={"model": self.model, "messages": messages, "response_format": {"type": "json_object"}, self.token_field: 512},
                ) as response:
                    response.raise_for_status()
                    receipt = response.headers.get("x-request-id")
                    body = bytearray()
                    for chunk in response.iter_bytes():
                        if monotonic() - start > 4:
                            raise ProviderFailure("provider_timeout")
                        body.extend(chunk)
                        if len(body) > 16 * 1024:
                            raise ProviderFailure("response_limit")
            payload = json.loads(body)
            value = json.loads(payload["choices"][0]["message"]["content"])
            marker = receipt or payload.get("id")
            fingerprint = sha256(marker.encode()).hexdigest() if isinstance(marker, str) and marker else None
            return ProviderReply(value, round((monotonic() - start) * 1000), fingerprint)
        except httpx.TimeoutException as error:
            raise ProviderFailure("provider_timeout") from error
        except httpx.HTTPStatusError as error:
            reason = {401: "provider_auth", 403: "provider_auth", 429: "provider_rate_limited"}.get(
                error.response.status_code, "provider_unavailable",
            )
            raise ProviderFailure(reason) from error
        except httpx.HTTPError as error:
            raise ProviderFailure("provider_unavailable") from error
        except (ValueError, TypeError, KeyError, IndexError, RecursionError) as error:
            raise ProviderFailure("invalid_format") from error
