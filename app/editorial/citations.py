from dataclasses import dataclass

from app.shared import BusinessError, identifier, number, object_input
from app.sources.lookup import resolve_segment


@dataclass(frozen=True)
class CitationRef:
    interview_id: str
    revision: int
    segment_id: str


def validate_citations(db, items):
    if not isinstance(items, list) or not items:
        raise BusinessError(422, '每节须有至少一条证言出处。')
    references = []
    for value in items:
        item = object_input(value, '证言引用')
        ref = CitationRef(
            identifier(item.get('interview_id'), '访谈号'),
            number(item.get('revision'), '原稿修订号'),
            identifier(item.get('segment_id'), '证言段号'),
        )
        resolve_segment(db, ref.interview_id, ref.revision, ref.segment_id)
        references.append(ref)
    return tuple(references)
