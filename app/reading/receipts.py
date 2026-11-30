from dataclasses import dataclass

from app.shared import BusinessError


@dataclass(frozen=True)
class Receipt:
    receipt_id: int
    operation_id: str
    session_id: int
    release_id: int
    section_id: str
    ordinal: int
    status: str


def initialize_receipts(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS reading_receipts (
            receipt_id INTEGER PRIMARY KEY,
            operation_id TEXT NOT NULL UNIQUE,
            session_id INTEGER NOT NULL,
            release_id INTEGER NOT NULL,
            section_id TEXT NOT NULL,
            ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
            status TEXT NOT NULL CHECK (status = 'accepted'),
            UNIQUE (session_id, section_id),
            UNIQUE (session_id, ordinal),
            FOREIGN KEY (session_id, release_id) REFERENCES reading_sessions (session_id, release_id)
        )
    ''')


def find_receipt(db, operation_id):
    row = db.execute('SELECT * FROM reading_receipts WHERE operation_id = ?', (operation_id,)).fetchone()
    return Receipt(**dict(row)) if row else None


def require_receipt(db, operation_id):
    receipt = find_receipt(db, operation_id)
    if receipt is None:
        raise BusinessError(404, '找不到该办理号。')
    return receipt


def list_receipts(db, session_id):
    rows = db.execute(
        'SELECT * FROM reading_receipts WHERE session_id = ? ORDER BY ordinal', (session_id,),
    )
    return tuple(Receipt(**dict(row)) for row in rows)


def store_receipt(db, operation_id, session_id, release_id, section_id, ordinal):
    cursor = db.execute(
        '''INSERT INTO reading_receipts (operation_id, session_id, release_id, section_id, ordinal, status)
           VALUES (?, ?, ?, ?, ?, 'accepted')''',
        (operation_id, session_id, release_id, section_id, ordinal),
    )
    return Receipt(cursor.lastrowid, operation_id, session_id, release_id, section_id, ordinal, 'accepted')
