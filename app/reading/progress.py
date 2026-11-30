from dataclasses import dataclass

from app.reading.receipts import Receipt, list_receipts
from app.reading.session import get_session
from app.release.readback import ReleasedSection, get_release


@dataclass(frozen=True)
class ReadingProgress:
    session_id: int
    release_id: int
    exhibit_id: str
    confirmed: tuple[Receipt, ...]
    next_section: ReleasedSection | None


def get_progress(db, session_id):
    session = get_session(db, session_id)
    release = get_release(db, session.release_id)
    confirmed = list_receipts(db, session_id)
    index = len(confirmed)
    next_section = release.sections[index] if index < len(release.sections) else None
    return ReadingProgress(session_id, release.release_id, release.exhibit_id, confirmed, next_section)
