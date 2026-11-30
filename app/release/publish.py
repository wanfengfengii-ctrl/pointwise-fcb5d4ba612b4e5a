from app.editorial.history import get_current_draft
from app.proof.lookup import get_approval, get_proof
from app.release.catalog import set_current_release
from app.release.readback import ReleasedSection, store_release
from app.shared import BusinessError, number


def publish_release(db, exhibit_id, approval_id):
    message = '签发需要该展文当前稿版的批准号。'
    try:
        number(approval_id, '批准号')
        approval = get_approval(db, approval_id)
    except BusinessError as exc:
        raise BusinessError(409, message) from exc
    proof = get_proof(db, approval.proof_id)
    draft = get_current_draft(db, exhibit_id)
    if (proof.exhibit_id, proof.version) != (draft.exhibit_id, draft.version):
        raise BusinessError(409, message)
    sections = tuple(
        ReleasedSection(item.section_id, item.title, item.body, item.start, item.end, item.citations)
        for item in proof.sections
    )
    release = store_release(
        db, exhibit_id, proof.version, proof.proof_id, approval.approval_id, proof.body, sections,
    )
    set_current_release(db, exhibit_id, release.release_id)
    return release
