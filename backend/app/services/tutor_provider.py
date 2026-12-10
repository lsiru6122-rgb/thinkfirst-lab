import json
from time import monotonic

import httpx


class ProviderFailure(Exception):
    pass


class TutorProvider:
    def __init__(self, url: str, model: str, key: str):
        self.url = url
        self.model = model
        self.key = key

    def generate(self, context: dict) -> object:
        messages = [
            {"role": "system", "content": (
                "你是繁體中文除錯導師。依資料選擇一個 question_choices 的完整句子，"
                "從 explanation_steps 依序選擇句子並用換行相隔，原樣使用 prediction_prompt。"
                "只傳回 JSON，欄位為 question、explanation、prediction_prompt。"
                "內容只有推演提問和提示，禁止程式碼、修復指令、預測答案及測資洩露。"
            )},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
        ]
        try:
            deadline = monotonic() + 4
            with httpx.Client(timeout=httpx.Timeout(3, connect=2), trust_env=False) as client:
                with client.stream(
                    "POST", self.url, headers={"Authorization": f"Bearer {self.key}"},
                    json={"model": self.model, "messages": messages, "response_format": {"type": "json_object"}},
                ) as response:
                    response.raise_for_status()
                    body = bytearray()
                    for chunk in response.iter_bytes():
                        if monotonic() > deadline:
                            raise ProviderFailure("provider_timeout")
                        body.extend(chunk)
                        if len(body) > 16 * 1024:
                            raise ProviderFailure("response_limit")
            value = json.loads(body)["choices"][0]["message"]["content"]
            return json.loads(value)
        except httpx.TimeoutException as error:
            raise ProviderFailure("provider_timeout") from error
        except httpx.HTTPError as error:
            raise ProviderFailure("provider_unavailable") from error
        except (ValueError, TypeError, KeyError, IndexError, RecursionError) as error:
            raise ProviderFailure("invalid_format") from error
