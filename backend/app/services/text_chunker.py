
from typing import Any


def chunk_text(
    text: str,
    max_chars: int = 6000,
    overlap: int = 500,
) -> list[dict[str, Any]]:
    """
    将长文本切分成多个文本块。

    特点：
    1. 优先在段落、句子边界切分。
    2. 每块最多 max_chars 个字符。
    3. 相邻文本块保留 overlap 个字符的上下文。
    4. 记录原文字符起止位置。
    """

    if not isinstance(text, str):
        raise TypeError("输入必须是字符串")

    if max_chars <= 0:
        raise ValueError("max_chars 必须大于 0")

    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap 必须大于等于 0 且小于 max_chars")

    if not text.strip():
        return []

    chunks = []

    start = 0
    text_length = len(text)

    separators = [
        "\n\n",
        "\n",
        "。", "！", "？",
        ". ", "! ", "? ",
        "；", "; ",
    ]

    while start < text_length:

        hard_end = min(
            start + max_chars,
            text_length,
        )

        end = hard_end

        # 如果还没有到文本末尾，
        # 优先寻找自然的切分位置。
        if hard_end < text_length:

            window = text[start:hard_end]

            best_position = -1
            best_separator = ""

            for separator in separators:

                position = window.rfind(separator)

                if position > best_position:
                    best_position = position
                    best_separator = separator

            # 避免在块的前半段过早切分
            if best_position >= max_chars * 0.55:

                end = (
                    start
                    + best_position
                    + len(best_separator)
                )

        raw_text = text[start:end]

        # 去掉块两端的空白，但保留原文准确位置
        left_trim = len(raw_text) - len(raw_text.lstrip())
        right_trim = len(raw_text.rstrip())

        actual_start = start + left_trim
        actual_end = start + right_trim

        content = text[actual_start:actual_end]

        if content:
            chunks.append({
                "chunk_index": len(chunks),
                "start_char": actual_start,
                "end_char": actual_end,
                "char_count": len(content),
                "content": content,
            })

        if end >= text_length:
            break

        # 下一块向前重叠一部分内容
        next_start = max(
            actual_start + 1,
            actual_end - overlap,
        )

        if next_start <= start:
            raise RuntimeError("文本分块未能正常推进")

        start = next_start

    return chunks
