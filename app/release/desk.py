from app.editorial.history import get_current_draft
from app.release.publish import publish_release
from app.release.readback import get_release
from app.shared import archive_url, desk_path, e, form_number, link, page, section_card, segment_url


def render_signing_page(db, exhibit_id, approval_id=''):
    draft = get_current_draft(db, exhibit_id)
    path = desk_path(exhibit_id)
    return page(f'签发台 · {exhibit_id}', (
        f'<p>当前工作稿 v{draft.version}</p>'
        f'<form id="sign" class="panel" method="post" action="{e(path)}/sign">'
        '<label for="approval_id">当前校样的批准号</label>'
        f'<input id="approval_id" name="approval_id" inputmode="numeric" value="{e(approval_id)}" required>'
        f'<button>签发并更新公开入口</button></form><p>{link(path + "/draft", "返回编稿和校样")}</p>'
    ))


def handle_publish_form(db, exhibit_id, form):
    approval_id = form_number(form.get('approval_id'), '当前校样的批准号', failure=409)
    release = publish_release(db, exhibit_id, approval_id)
    return _archive_page(release, published=True)


def render_archive_page(db, release_id):
    return _archive_page(get_release(db, release_id))


def _archive_page(release, *, published=False):
    issued = '<p>签发成功，公开入口已更新。</p>' if published else ''
    cards = ''.join(section_card(section) for section in release.sections)
    public = f'/exhibits/{segment_url(release.exhibit_id)}'
    return page(f'发行原件 #{release.release_id}', (
        f'{issued}<p>展文 {e(release.exhibit_id)} · 稿版 v{release.version} · '
        f'校样 #{release.proof_id} · 批准 #{release.approval_id}</p>'
        f'<p>{link(archive_url(release.release_id), "原号查阅链接")} · {link(public, "当前公开入口")}</p>'
        f'{cards}'
    ))
