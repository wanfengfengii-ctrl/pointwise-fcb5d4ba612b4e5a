from dataclasses import dataclass

from app.shared import BusinessError, identifier, object_input, text


@dataclass(frozen=True)
class EvidenceSegment:
    segment_id: str
    body: str


def validate_segments(items):
    if not isinstance(items, list) or not items:
        raise BusinessError(422, '请提交有序且非空的证言段列表。')
    segments = []
    seen = set()
    for item in items:
        value = object_input(item, '证言段')
        segment_id = identifier(value.get('segment_id'), '证言段号')
        if segment_id in seen:
            raise BusinessError(422, f'证言段号重复：{segment_id}。')
        body = text(value.get('body'), '证言正文')
        seen.add(segment_id)
        segments.append(EvidenceSegment(segment_id, body))
    return tuple(segments)
