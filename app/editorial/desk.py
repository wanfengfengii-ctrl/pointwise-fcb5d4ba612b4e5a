import json
from dataclasses import asdict

from app.editorial.drafts import save_draft
from app.editorial.history import get_current_draft
from app.shared import desk_path, e, form_number, hidden, json_field, link, page


def render_draft_page(db, exhibit_id, *, saved=False):
    draft = get_current_draft(db, exhibit_id)
    target = desk_path(exhibit_id)
    version = hidden('version', draft.version)
    sections = json.dumps([asdict(item) for item in draft.sections], ensure_ascii=False, indent=2)
    status = '已保存。' if saved else ''
    compose = ''
    if draft.version:
        compose = (
            f'<form id="compose" method="post" action="{e(target)}/compose">{version}'
            '<button>从现稿生成校样</button></form>'
        )
    return page(f'编排展文 · {exhibit_id}', (
        f'<p>{status}当前稿版 <strong>v{draft.version}</strong></p>'
        f'<form id="draft" class="panel" method="post" action="{e(target)}/draft">{version}'
        '<label for="sections">有序展节与证言出处 · JSON 数组</label>'
        f'<textarea id="sections" name="sections" spellcheck="false" required>{e(sections)}</textarea>'
        '<button>保存新稿版</button></form>'
        f'{compose}<p>{link(target + "/sign", "去签发台")}</p>'
    ))


def handle_draft_form(db, exhibit_id, form):
    version = form_number(form.get('version'), '稿版', minimum=0)
    save_draft(db, exhibit_id, version, json_field(form, 'sections', '展节'))
    return render_draft_page(db, exhibit_id, saved=True)
