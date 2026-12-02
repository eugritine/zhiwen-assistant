
import asyncio

from backend.app.services.deepseek_client import chat_completion


async def main():

    print("========== 智文助手 DeepSeek 真实调用测试 ==========")

    messages = [
        {
            "role": "system",
            "content": "你是一名专业的学术论文审稿专家。"
        },
        {
            "role": "user",
            "content": "请用中文简要介绍学术论文审查最重要的五个维度。"
        }
    ]

    try:

        print("正在请求 DeepSeek...")
        
        result = await chat_completion(
            messages=messages,
            temperature=0.2,
            max_tokens=800,
        )

        print("\n========== AI 返回结果 ==========")

        print(result["content"])

        print("\n========== Token 使用情况 ==========")

        print("模型：", result["model"])
        print("输入 Token：", result["prompt_tokens"])
        print("输出 Token：", result["completion_tokens"])
        print("总 Token：", result["total_tokens"])

        print("\n========== 测试结果 ==========")
        print("DeepSeek API 调用成功！")

    except Exception as error:

        print("\nDeepSeek API 调用失败")
        print("错误类型：", type(error).__name__)
        print("错误信息：", str(error))


if __name__ == "__main__":
    asyncio.run(main())
