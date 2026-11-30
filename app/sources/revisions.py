from dataclasses import dataclass

from app.shared import BusinessError
from app.sources.segments import EvidenceSegment


@dataclass(frozen=True)
class SourceRevision:
    interview_id: str
    revision: int
    segments: tuple[EvidenceSegment, ...]


def initialize_sources(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS source_revisions (
            interview_id TEXT NOT NULL,
            revision INTEGER NOT NULL CHECK (revision > 0),
            PRIMARY KEY (interview_id, revision)
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS source_segments (
            interview_id TEXT NOT NULL,
            revision INTEGER NOT NULL,
            segment_id TEXT NOT NULL,
            ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
            body TEXT NOT NULL,
            PRIMARY KEY (interview_id, revision, segment_id),
            UNIQUE (interview_id, revision, ordinal),
            FOREIGN KEY (interview_id, revision)
                REFERENCES source_revisions (interview_id, revision)
        )
    ''')


def insert_revision(db, interview_id, segments):
    revision = db.execute(
        'SELECT COALESCE(MAX(revision), 0) + 1 FROM source_revisions WHERE interview_id = ?',
        (interview_id,),
    ).fetchone()[0]
    db.execute('INSERT INTO source_revisions VALUES (?, ?)', (interview_id, revision))
    db.executemany(
        '''INSERT INTO source_segments (interview_id, revision, segment_id, ordinal, body)
           VALUES (?, ?, ?, ?, ?)''',
        ((interview_id, revision, item.segment_id, index, item.body)
         for index, item in enumerate(segments)),
    )
    return SourceRevision(interview_id, revision, segments)


def load_revision(db, interview_id, revision):
    rows = db.execute(
        '''SELECT segment_id, body FROM source_segments
           WHERE interview_id = ? AND revision = ? ORDER BY ordinal''',
        (interview_id, revision),
    ).fetchall()
    if not rows:
        raise BusinessError(404, '找不到该访谈修订。')
    segments = tuple(EvidenceSegment(row['segment_id'], row['body']) for row in rows)
    return SourceRevision(interview_id, revision, segments)
