from app.reading.progress import get_progress
from app.reading.receipts import find_receipt, store_receipt
from app.shared import BusinessError, identifier, number


def confirm_section(db, session_id, release_id, section_id, operation_id):
    operation_id = identifier(operation_id, '办理号')
    existing = find_receipt(db, operation_id)
    if existing is not None:
        original = (existing.session_id, existing.release_id, existing.section_id)
        if type(release_id) is not int or (session_id, release_id, section_id) != original:
            raise BusinessError(409, '该办理号已受理，提交参数与原办理不同。')
        return existing

    release_id = number(release_id, '所见发行号')
    section_id = identifier(section_id, '节位')
    progress = get_progress(db, session_id)
    if release_id != progress.release_id:
        raise BusinessError(409, '所见发行与原读程的发行不同。')
    if progress.next_section is None:
        raise BusinessError(409, '该读程已经读完。')
    if progress.next_section.section_id != section_id:
        raise BusinessError(409, '请确认原读程当前呈现的节位。')
    return store_receipt(db, operation_id, session_id, release_id, section_id, len(progress.confirmed))
