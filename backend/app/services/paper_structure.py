import re
from typing import Any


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
    line = line.strip()

    line = re.sub(r"\s+", " ", line)

    line = line.strip(
        " \t\r\n:：—–-"
    )

    return line


def detect_heading(line: str) -> str | None:
    """匹配单独成行的章节标题，可带阿拉伯数字或罗马数字编号。"""

    normalized = normalize_heading(line)

    if not normalized:
        return None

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
    """提取章节正文。原文起始偏移量从标题行算起。"""

    if not isinstance(text, str):
        raise TypeError("论文正文必须是字符串")

    if not text.strip():
        return {
            "title_candidate": "",
            "sections": [],
            "section_summary": {},
            "recognized_count": 0,
        }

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

    if headings:
        title_candidate = text[
            :headings[0]["start_char"]
        ].strip()
    else:
        title_candidate = "\n".join(
            text.splitlines()[:8]
        ).strip()

    sections = []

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

