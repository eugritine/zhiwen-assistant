
import re
from typing import Any


# 论文常见章节及其别名
SECTION_PATTERNS = {
    "abstract": [
        r"abstract",
        r"summary",
    ],
    "keywords": [
        r"keywords?",
        r"index\s+terms?",
    ],
    "introduction": [
        r"introduction",
        r"background",
    ],
    "related_work": [
        r"related\s+work",
        r"literature\s+review",
        r"related\s+studies",
    ],
    "method": [
        r"method",
        r"methods",
        r"methodology",
        r"proposed\s+method",
        r"proposed\s+approach",
        r"framework",
        r"approach",
    ],
    "experiments": [
        r"experiments?",
        r"experimental\s+setup",
        r"experimental\s+settings",
        r"implementation\s+details",
    ],
    "results": [
        r"results?",
        r"experimental\s+results",
        r"evaluation",
        r"performance\s+evaluation",
    ],
    "discussion": [
        r"discussion",
        r"analysis",
        r"ablation\s+study",
    ],
    "conclusion": [
        r"conclusions?",
        r"concluding\s+remarks",
        r"future\s+work",
    ],
    "references": [
        r"references",
        r"bibliography",
        r"works\s+cited",
    ],
    "appendix": [
        r"appendix(?:\s+[a-z])?",
        r"supplementary\s+material",
    ],
}


def normalize_heading(line: str) -> str:
    """清理章节标题。"""

    line = line.strip()

    line = re.sub(r"\s+", " ", line)

    line = line.strip(
        " \t\r\n:：—–-"
    )

    return line


def detect_heading(line: str) -> str | None:
    """
    识别独立成行的论文标题。

    支持：
    Abstract
    1 Introduction
    1. Introduction
    2.1 Dataset
    IV. Experiments
    References
    """

    normalized = normalize_heading(line)

    if not normalized:
        return None

    # 章节编号允许存在，也允许不存在
    prefix = (
        r"(?:(?:"
        r"\d+(?:\.\d+)*"
        r"|[IVXLCDM]+"
        r")[.)]?\s+)?"
    )

    for section_name, patterns in SECTION_PATTERNS.items():

        for pattern in patterns:

            expression = (
                r"^"
                + prefix
                + r"(?:"
                + pattern
                + r")"
                + r"\s*[:：]?$"
            )

            if re.fullmatch(
                expression,
                normalized,
                flags=re.IGNORECASE,
            ):
                return section_name

    return None


def extract_sections(text: str) -> dict[str, Any]:
    """
    识别论文结构并提取章节正文。

    保留原文字符位置，供后续 AI 审查定位使用。
    """

    if not isinstance(text, str):
        raise TypeError("论文正文必须是字符串")

    if not text.strip():
        return {
            "title_candidate": "",
            "sections": [],
            "section_summary": {},
            "recognized_count": 0,
        }

    # 记录每行的原文位置
    lines = text.splitlines(keepends=True)

    headings = []

    position = 0

    for line in lines:

        section_name = detect_heading(line)

        if section_name:

            headings.append({
                "section_name": section_name,
                "heading": line.strip(),
                "start_char": position,
                "end_char": position + len(line),
            })

        position += len(line)

    # 过滤明显重复的 Abstract 和 References 标题
    filtered = []

    seen_boundary_sections = set()

    for heading in headings:

        name = heading["section_name"]

        if name in ("abstract", "references"):

            if name in seen_boundary_sections:
                continue

            seen_boundary_sections.add(name)

        filtered.append(heading)

    headings = filtered

    # 提取标题候选内容
    if headings:
        title_candidate = text[
            :headings[0]["start_char"]
        ].strip()
    else:
        title_candidate = "\n".join(
            text.splitlines()[:8]
        ).strip()

    sections = []

    # 按照章节标题确定章节边界
    for index, heading in enumerate(headings):

        content_start = heading["end_char"]

        if index + 1 < len(headings):

            content_end = headings[index + 1]["start_char"]

        else:

            content_end = len(text)

        content = text[
            content_start:content_end
        ].strip()

        sections.append({
            "section_index": index,
            "section_name": heading["section_name"],
            "heading": heading["heading"],
            "start_char": heading["start_char"],
            "end_char": content_end,
            "content": content,
            "char_count": len(content),
        })

    # 统计章节
    summary = {}

    for section in sections:

        name = section["section_name"]

        summary[name] = summary.get(name, 0) + 1

    return {
        "title_candidate": title_candidate[:2000],
        "sections": sections,
        "section_summary": summary,
        "recognized_count": len(sections),
    }

