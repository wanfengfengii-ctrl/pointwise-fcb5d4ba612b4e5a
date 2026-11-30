from app.shared import BusinessError


def initialize_catalog(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS release_catalog (
            exhibit_id TEXT PRIMARY KEY NOT NULL,
            release_id INTEGER NOT NULL,
            FOREIGN KEY (exhibit_id, release_id) REFERENCES releases (exhibit_id, release_id)
        )
    ''')


def get_current_release_id(db, exhibit_id):
    row = db.execute('SELECT release_id FROM release_catalog WHERE exhibit_id = ?', (exhibit_id,)).fetchone()
    if row is None:
        raise BusinessError(404, '该展文尚未公开发行。')
    return row['release_id']


def set_current_release(db, exhibit_id, release_id):
    db.execute(
        '''INSERT INTO release_catalog (exhibit_id, release_id) VALUES (?, ?)
           ON CONFLICT (exhibit_id) DO UPDATE SET release_id = excluded.release_id''',
        (exhibit_id, release_id),
    )
