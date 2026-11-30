import json
from dataclasses import asdict, dataclass

from app.editorial.citations import CitationRef
from app.shared import BusinessError


@dataclass(frozen=True)
class ProofSection:
    section_id: str
    title: str
    body: str
    start: int
    end: int
    citations: tuple[CitationRef, ...]


@dataclass(frozen=True)
class ProofSnapshot:
    proof_id: int
    exhibit_id: str
    version: int
    body: str
    sections: tuple[ProofSection, ...]


@dataclass(frozen=True)
class ApprovalRecord:
    approval_id: int
    proof_id: int


def initialize_proofs(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS proofs (
            proof_id INTEGER PRIMARY KEY,
            exhibit_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            body TEXT NOT NULL,
            sections_json TEXT NOT NULL,
            FOREIGN KEY (exhibit_id, version) REFERENCES draft_versions (exhibit_id, version)
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS approvals (
            approval_id INTEGER PRIMARY KEY,
            proof_id INTEGER NOT NULL REFERENCES proofs (proof_id),
            UNIQUE (approval_id, proof_id)
        )
    ''')


def store_proof(db, exhibit_id, version, body, sections):
    encoded = json.dumps([asdict(item) for item in sections], ensure_ascii=False)
    cursor = db.execute(
        'INSERT INTO proofs (exhibit_id, version, body, sections_json) VALUES (?, ?, ?, ?)',
        (exhibit_id, version, body, encoded),
    )
    return ProofSnapshot(cursor.lastrowid, exhibit_id, version, body, sections)


def get_proof(db, proof_id):
    row = db.execute('SELECT * FROM proofs WHERE proof_id = ?', (proof_id,)).fetchone()
    if row is None:
        raise BusinessError(404, '找不到该校样。')
    sections = []
    for item in json.loads(row['sections_json']):
        item['citations'] = tuple(CitationRef(**ref) for ref in item['citations'])
        sections.append(ProofSection(**item))
    return ProofSnapshot(row['proof_id'], row['exhibit_id'], row['version'], row['body'], tuple(sections))


def store_approval(db, proof_id):
    cursor = db.execute('INSERT INTO approvals (proof_id) VALUES (?)', (proof_id,))
    return ApprovalRecord(cursor.lastrowid, proof_id)


def get_approval(db, approval_id):
    row = db.execute('SELECT * FROM approvals WHERE approval_id = ?', (approval_id,)).fetchone()
    if row is None:
        raise BusinessError(404, '找不到该批准记录。')
    return ApprovalRecord(row['approval_id'], row['proof_id'])


def list_approvals(db, proof_id):
    get_proof(db, proof_id)
    rows = db.execute('SELECT * FROM approvals WHERE proof_id = ? ORDER BY approval_id', (proof_id,))
    return tuple(ApprovalRecord(row['approval_id'], row['proof_id']) for row in rows)
