from backend.app.services.deepseek_client import (
    AI_PROVIDER,
    AI_API_KEY,
    AI_BASE_URL,
    AI_MODEL,
    get_ai_client,
)


def main():
    print("========== DeepSeek 配置检查 ==========")

    print("模型提供商：", AI_PROVIDER)
    print("API 地址：", AI_BASE_URL)
    print("模型名称：", AI_MODEL)

    print(
        "API Key：",
        "已配置" if AI_API_KEY else "尚未配置"
    )

    if not AI_API_KEY:
        print("\n配置检查完成，但尚未配置 API Key。")
        return

    client = get_ai_client()

    print("\nDeepSeek 客户端创建成功！")

    # 实际请求见 test_deepseek_call.py。
    import asyncio
    asyncio.run(client.close())


if __name__ == "__main__":
    main()
