
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import AsyncOpenAI


# 加载项目根目录 .env
PROJECT_ROOT = Path(__file__).resolve().parents[3]

load_dotenv(PROJECT_ROOT / ".env")


AI_PROVIDER = os.getenv("AI_PROVIDER", "deepseek")

AI_API_KEY = os.getenv(
    "AI_API_KEY", ""
).strip()

AI_BASE_URL = os.getenv(
    "AI_BASE_URL",
    "https://api.deepseek.com",
)

AI_MODEL = os.getenv(
    "AI_MODEL",
    "deepseek-flash",
)

AI_TIMEOUT = int(
    os.getenv("AI_TIMEOUT", "120")
)


def get_ai_client(max_retries: int = 2) -> AsyncOpenAI:

    if AI_PROVIDER != "deepseek":
        raise RuntimeError(
            f"暂不支持模型提供商：{AI_PROVIDER}"
        )

    if not AI_API_KEY:
        raise RuntimeError(
            "未配置 AI_API_KEY，请检查 .env"
        )

    return AsyncOpenAI(
        api_key=AI_API_KEY,
        base_url=AI_BASE_URL,
        timeout=AI_TIMEOUT,
        max_retries=max_retries,
    )


async def chat_completion(
    messages: list[dict[str, Any]],
    temperature: float = 0.2,
    max_tokens: int = 4000,
    response_format: dict[str, str] | None = None,
    max_retries: int = 0,
) -> dict[str, Any]:

    if not messages:
        raise ValueError("messages 不能为空")

    client = get_ai_client(max_retries=max_retries)

    try:

        request_args = {
            "model": AI_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        # 支持 JSON Mode
        if response_format is not None:
            request_args["response_format"] = response_format

        response = await client.chat.completions.create(
            **request_args
        )

        choice = response.choices[0]

        content = choice.message.content or ""

        usage = response.usage

        return {
            "content": content,
            "model": response.model,

            "prompt_tokens": (
                usage.prompt_tokens if usage else 0
            ),

            "completion_tokens": (
                usage.completion_tokens if usage else 0
            ),

            "total_tokens": (
                usage.total_tokens if usage else 0
            ),

            "finish_reason": choice.finish_reason,
        }

    finally:
        await client.close()

