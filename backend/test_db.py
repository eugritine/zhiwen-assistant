
import asyncio
import getpass
import asyncmy


async def main():
    print("正在连接智文助手数据库...")

    password = getpass.getpass("请输入 MySQL 应用用户密码：")

    connection = await asyncmy.connect(
        host="127.0.0.1",
        port=3306,
        user="zhiwen",
        password=password,
        db="zhiwen",
        charset="utf8mb4"
    )

    async with connection.cursor() as cursor:
        await cursor.execute(
            "SELECT DATABASE(), VERSION()"
        )

        result = await cursor.fetchone()

        print("数据库名称：", result[0])
        print("MySQL 版本：", result[1])

    connection.close()

    print("Python 连接 MySQL 成功！")


if __name__ == "__main__":
    asyncio.run(main())
