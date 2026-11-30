from app.editorial.history import DraftVersion, get_current_draft, store_draft_version
from app.editorial.sections import validate_section_order
from app.shared import BusinessError, identifier, number


def save_draft(db, exhibit_id, version, sections):
    exhibit_id = identifier(exhibit_id, '展文号')
    version = number(version, '稿版', minimum=0)
    current = get_current_draft(db, exhibit_id)
    if version != current.version:
        raise BusinessError(409, f'所见稿版已过时，现稿为 v{current.version}。')
    ordered_sections = validate_section_order(db, sections)
    return store_draft_version(db, DraftVersion(exhibit_id, version + 1, ordered_sections))
