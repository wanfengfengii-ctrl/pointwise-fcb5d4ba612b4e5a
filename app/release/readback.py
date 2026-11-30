import json
from dataclasses import asdict, dataclass

from app.editorial.citations import CitationRef
from app.shared import BusinessError


@dataclass(frozen=True)
class ReleasedSection:
    section_id: str
    title: str
    body: str
    start: int
    end: int
    citations: tuple[CitationRef, ...]


@dataclass(frozen=True)
class ReleaseSnapshot:
    release_id: int
    exhibit_id: str
    version: int
    proof_id: int
    approval_id: int
    body: str
    sections: tuple[ReleasedSection, ...]


def initialize_releases(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS releases (
            release_id INTEGER PRIMARY KEY,
            exhibit_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            proof_id INTEGER NOT NULL,
            approval_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            sections_json TEXT NOT NULL,
            UNIQUE (exhibit_id, release_id),
            FOREIGN KEY (approval_id, proof_id) REFERENCES approvals (approval_id, proof_id),
            FOREIGN KEY (exhibit_id, version) REFERENCES draft_versions (exhibit_id, version)
        )
    ''')


def store_release(db, exhibit_id, version, proof_id, approval_id, body, sections):
    encoded = json.dumps([asdict(item) for item in sections], ensure_ascii=False)
    cursor = db.execute(
        '''INSERT INTO releases (exhibit_id, version, proof_id, approval_id, body, sections_json)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (exhibit_id, version, proof_id, approval_id, body, encoded),
    )
    return ReleaseSnapshot(cursor.lastrowid, exhibit_id, version, proof_id, approval_id, body, sections)


def get_release(db, release_id):
    row = db.execute('SELECT * FROM releases WHERE release_id = ?', (release_id,)).fetchone()
    if row is None:
        raise BusinessError(404, '找不到该发行。')
    sections = []
    for item in json.loads(row['sections_json']):
        item['citations'] = tuple(CitationRef(**ref) for ref in item['citations'])
        sections.append(ReleasedSection(**item))
    return ReleaseSnapshot(
        row['release_id'], row['exhibit_id'], row['version'], row['proof_id'],
        row['approval_id'], row['body'], tuple(sections),
    )
