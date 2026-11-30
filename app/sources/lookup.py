from app.shared import BusinessError
from app.sources.revisions import load_revision
from app.sources.segments import EvidenceSegment


def get_revision(db, interview_id, revision):
    return load_revision(db, interview_id, revision)


def resolve_segment(db, interview_id, revision, segment_id):
    row = db.execute(
        '''SELECT segment_id, body FROM source_segments
           WHERE interview_id = ? AND revision = ? AND segment_id = ?''',
        (interview_id, revision, segment_id),
    ).fetchone()
    if row is None:
        raise BusinessError(422, f'找不到证言出处 {interview_id} / r{revision} / {segment_id}。')
    return EvidenceSegment(row['segment_id'], row['body'])
