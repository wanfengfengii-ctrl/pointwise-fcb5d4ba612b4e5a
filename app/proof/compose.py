from app.editorial.history import get_current_draft
from app.proof.lookup import ProofSection, store_proof
from app.proof.positions import SECTION_SEPARATOR, assemble_section_body, measure_positions
from app.shared import BusinessError, number
from app.sources.lookup import resolve_segment


def compose_proof(db, exhibit_id, version):
    version = number(version, '稿版', minimum=0)
    draft = get_current_draft(db, exhibit_id)
    if version != draft.version:
        raise BusinessError(409, '请从现稿重新生成校样。')
    if not draft.sections:
        raise BusinessError(422, '空工作稿无法生成校样。')
    bodies = [
        assemble_section_body(
            resolve_segment(db, ref.interview_id, ref.revision, ref.segment_id).body
            for ref in section.citations
        )
        for section in draft.sections
    ]
    positions = measure_positions(bodies)
    sections = tuple(
        ProofSection(section.section_id, section.title, body, start, end, section.citations)
        for section, body, (start, end) in zip(draft.sections, bodies, positions, strict=True)
    )
    return store_proof(db, exhibit_id, version, SECTION_SEPARATOR.join(bodies), sections)
