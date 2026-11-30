from app.shared import identifier
from app.sources.revisions import insert_revision
from app.sources.segments import validate_segments


def intake_interview(db, interview_id, segments):
    interview_id = identifier(interview_id, '访谈号')
    return insert_revision(db, interview_id, validate_segments(segments))
