from app.release.catalog import get_current_release_id
from app.release.readback import get_release
from app.shared import e, hidden, page


def exhibit_title(exhibit_id):
    return '渡口' if exhibit_id == 'ferry' else exhibit_id


def resolve_public_entry(db, exhibit_id):
    return get_release(db, get_current_release_id(db, exhibit_id))


def render_public_entry(db, exhibit_id):
    release = resolve_public_entry(db, exhibit_id)
    sections = ''.join(f'<li>{e(section.title)}</li>' for section in release.sections)
    return page(exhibit_title(exhibit_id), (
        f'<p>公开发行 <strong>#{release.release_id}</strong></p>'
        f'<section><h2>展节</h2><ol>{sections}</ol>'
        '<form id="start" method="post" action="/reading">'
        f'{hidden("release_id", release.release_id)}<button>开始跟读</button></form></section>'
    ))
