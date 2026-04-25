import os
import time

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, APIError, NOT_GIVEN

load_dotenv()

_JSON_OBJECT_MODELS = {"gpt-4o", "gpt-4o-mini", "gpt-4-turbo"}


def call_llm(
    system_prompt: str,
    user_message: str,
    model: str = None,
    max_tokens: int = 1000,
    expect_json: bool = True,
) -> str:
    """
    Gọi OpenAI Chat Completions API.

    - Đọc OPENAI_API_KEY từ env
    - Nếu model=None: dùng OPENAI_MODEL env var, default gpt-4o-mini
    - Nếu expect_json=True và model hỗ trợ: dùng response_format json_object
    - Retry 1 lần nếu gặp RateLimitError (sleep 10s)
    """
    if model is None:
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    supports_json = any(model.startswith(m) for m in _JSON_OBJECT_MODELS)
    response_format = {"type": "json_object"} if (expect_json and supports_json) else NOT_GIVEN

    def _call():
        return client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            max_tokens=max_tokens,
            response_format=response_format,
        )

    try:
        response = _call()
    except RateLimitError:
        time.sleep(10)
        response = _call()
    except APIError as e:
        raise RuntimeError(f"OpenAI API error: {e}") from e

    return response.choices[0].message.content
