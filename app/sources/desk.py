import json

from app.shared import e, json_field, link, page, segment_url
from app.sources.intake import intake_interview
from app.sources.lookup import get_revision


def render_intake_page():
    return page('点收访谈', '''
        <form id="intake" class="panel" method="post" action="/desk/intake">
          <label for="interview_id">访谈号</label>
          <input id="interview_id" name="interview_id" required>
          <label for="segments">有序证言段 · JSON 数组</label>
          <textarea id="segments" name="segments" required>[{"segment_id":"甲","body":""}]</textarea>
          <button>登记原稿修订</button>
        </form>''')


def handle_intake_form(db, form):
    revision = intake_interview(db, form.get('interview_id'), json_field(form, 'segments', '证言段'))
    return _revision_page(revision)


def render_revision_page(db, interview_id, revision):
    return _revision_page(get_revision(db, interview_id, revision))


def _revision_page(revision):
    address = f'/desk/sources/{segment_url(revision.interview_id)}/{revision.revision}'
    parts = [f'<p>{link(address, "原修订链接")}</p>']
    for segment in revision.segments:
        locator = json.dumps({
            'interview_id': revision.interview_id,
            'revision': revision.revision,
            'segment_id': segment.segment_id,
        }, ensure_ascii=False)
        parts.append(
            f'<section><h2>证言 {e(segment.segment_id)}</h2>'
            f'<pre class="evidence">\n{e(segment.body)}</pre>'
            f'<p><code>{e(locator)}</code></p></section>'
        )
    return page(f'原稿 {revision.interview_id} · r{revision.revision}', ''.join(parts))
