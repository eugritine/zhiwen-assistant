"""可追溯的公开表达规范摘要，不是运行时逐篇文献检索。只借鉴表达，不移植事实或条款。"""
from copy import deepcopy

REFERENCES = {
    'paper': [
        {'title': 'Nature Methods — So you’re writing a paper',
         'url': 'https://www.nature.com/articles/nmeth.4532',
         'access': '公开索引摘要',
         'principles': ['优先让科学叙述清晰、准确且有说服力，不以复杂词句冒充专业。', '标题、摘要和正文的信息应明确一致，不夸大结论。']},
        {'title': 'Nature Scitable — Effective Writing',
         'url': 'https://www.nature.com/scitable/topicpage/effective-writing-13815989/',
         'access': '公开索引摘要',
         'principles': ['主句承载主要信息，句子主题清楚，减少不必要的绕行。', '依据读者需要选择主动或被动表达，保持准确、清晰、简洁。']},
    ],
    'contract': [
        {'title': 'GOV.UK CMA — Writing a fair contract for customers',
         'url': 'https://www.gov.uk/guidance/writing-a-fair-contract-for-customers',
         'access': '公开写作指导页面',
         'principles': ['用清楚的句子和小标题组织条款，避免不必要的交叉引用使人难以理解。', '只借鉴明确表达的方法，不套用外国法律、改变条款或声称适用某一司法辖区。']},
    ],
    'proposal': [
        {'title': 'UKRI ESRC — How to write a good application',
         'url': 'https://www.ukri.org/councils/esrc/guidance-for-applicants/how-to-write-a-good-application/',
         'access': '公开项目申请指南',
         'principles': ['把研究设想说明为可理解、可执行的计划，清楚交代方法与步骤。', '用清晰的段落和小节展示内容，专业术语应服务于理解，不代替具体说明。', '保留原稿目标、成本、时间和资源，不凭参考指南编造承诺或成果。']},
    ],
    'general': [
        {'title': 'Nature Scitable — Effective Writing（仅取清晰表达原则）',
         'url': 'https://www.nature.com/scitable/topicpage/effective-writing-13815989/',
         'access': '公开索引摘要',
         'principles': ['先让读者准确理解，再调整语气、节奏和衔接。', '主要信息突出，避免含混、冗余和刻意堆砌，不强加学术文风。']},
    ],
}


def get_writing_references(document_type):
    if document_type not in REFERENCES:
        raise ValueError('文稿类型无效')
    return {'mode': 'curated_public_guidance', 'checked_on': '2026-11-15',
            'scope': '公开写作指南和可核对的摘要，非针对当前文稿的实时顶刊全文检索',
            'sources': deepcopy(REFERENCES[document_type])}
