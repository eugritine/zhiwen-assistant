"""报价只使用整数分：每千字符 20 元，按实际字符比例计价，最低 50 元。"""
UNIT_PRICE_FEN = 2000
UNIT_CHARS = 1000
MINIMUM_FEE_FEN = 5000


def quote_for_chars(char_count: int) -> dict:
    if not isinstance(char_count, int) or isinstance(char_count, bool) or char_count <= 0:
        raise ValueError("字符数必须为正整数")
    return {"char_count": char_count, "price_fen": max(MINIMUM_FEE_FEN, char_count * 2),
            "unit_price_fen": UNIT_PRICE_FEN, "unit_chars": UNIT_CHARS,
            "minimum_fee_fen": MINIMUM_FEE_FEN, "currency": "CNY",
            "billing_rule": "pro_rata_per_character", "payment_enabled": False,
            "dispatch_enabled": False, "mode": "local_internal_test"}
