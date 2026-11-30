from dataclasses import dataclass

from app.release.readback import get_release
from app.shared import BusinessError, number


@dataclass(frozen=True)
class ReadingSession:
    session_id: int
    release_id: int


def initialize_sessions(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS reading_sessions (
            session_id INTEGER PRIMARY KEY,
            release_id INTEGER NOT NULL REFERENCES releases (release_id),
            UNIQUE (session_id, release_id)
        )
    ''')


def start_session(db, release_id):
    release_id = number(release_id, '发行号')
    get_release(db, release_id)
    cursor = db.execute('INSERT INTO reading_sessions (release_id) VALUES (?)', (release_id,))
    return ReadingSession(cursor.lastrowid, release_id)


def get_session(db, session_id):
    row = db.execute('SELECT * FROM reading_sessions WHERE session_id = ?', (session_id,)).fetchone()
    if row is None:
        raise BusinessError(404, '找不到该读程。')
    return ReadingSession(row['session_id'], row['release_id'])
