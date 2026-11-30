from dataclasses import dataclass

from app.editorial.citations import CitationRef, validate_citations
from app.shared import BusinessError, identifier, object_input, text


@dataclass(frozen=True)
class DraftSection:
    section_id: str
    title: str
    citations: tuple[CitationRef, ...]


def validate_section_order(db, items):
    if not isinstance(items, list):
        raise BusinessError(422, '展节须按数组顺序提交。')
    sections = []
    seen = set()
    for value in items:
        item = object_input(value, '展节')
        section_id = identifier(item.get('section_id'), '展节号')
        if section_id in seen:
            raise BusinessError(422, f'展节号重复：{section_id}。')
        title = text(item.get('title'), '展节标题')
        citations = validate_citations(db, item.get('citations'))
        sections.append(DraftSection(section_id, title, citations))
        seen.add(section_id)
    return tuple(sections)
