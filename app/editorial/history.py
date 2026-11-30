import json
from dataclasses import asdict, dataclass

from app.editorial.citations import CitationRef
from app.editorial.sections import DraftSection
from app.shared import BusinessError


@dataclass(frozen=True)
class DraftVersion:
    exhibit_id: str
    version: int
    sections: tuple[DraftSection, ...]


def initialize_drafts(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS draft_versions (
            exhibit_id TEXT NOT NULL,
            version INTEGER NOT NULL CHECK (version > 0),
            sections_json TEXT NOT NULL,
            PRIMARY KEY (exhibit_id, version)
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS draft_heads (
            exhibit_id TEXT PRIMARY KEY NOT NULL,
            version INTEGER NOT NULL,
            FOREIGN KEY (exhibit_id, version) REFERENCES draft_versions (exhibit_id, version)
        )
    ''')


def _read_draft(row):
    sections = tuple(
        DraftSection(item['section_id'], item['title'],
                     tuple(CitationRef(**ref) for ref in item['citations']))
        for item in json.loads(row['sections_json'])
    )
    return DraftVersion(row['exhibit_id'], row['version'], sections)


def get_current_draft(db, exhibit_id):
    row = db.execute(
        '''SELECT v.* FROM draft_heads h JOIN draft_versions v USING (exhibit_id, version)
           WHERE h.exhibit_id = ?''',
        (exhibit_id,),
    ).fetchone()
    return _read_draft(row) if row else DraftVersion(exhibit_id, 0, ())


def get_draft_version(db, exhibit_id, version):
    row = db.execute(
        'SELECT * FROM draft_versions WHERE exhibit_id = ? AND version = ?',
        (exhibit_id, version),
    ).fetchone()
    if row is None:
        raise BusinessError(404, '找不到该工作稿版。')
    return _read_draft(row)


def store_draft_version(db, draft):
    encoded = json.dumps([asdict(section) for section in draft.sections], ensure_ascii=False)
    db.execute('INSERT INTO draft_versions VALUES (?, ?, ?)', (draft.exhibit_id, draft.version, encoded))
    db.execute(
        '''INSERT INTO draft_heads (exhibit_id, version) VALUES (?, ?)
           ON CONFLICT (exhibit_id) DO UPDATE SET version = excluded.version''',
        (draft.exhibit_id, draft.version),
    )
    return draft
