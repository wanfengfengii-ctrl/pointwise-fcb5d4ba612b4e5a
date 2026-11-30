from uuid import uuid4

from app.reading.advance import confirm_section
from app.reading.progress import get_progress
from app.reading.receipts import require_receipt
from app.reading.session import start_session
from app.release.entry import exhibit_title
from app.shared import e, form_number, hidden, link, page, receipt_url, section_card


def render_reading_page(db, session_id):
    progress = get_progress(db, session_id)
    document = exhibit_title(progress.exhibit_id)
    heading = f'<p>发行 #{progress.release_id} · 读程 #{session_id}</p>'
    if progress.next_section is None:
        parts = []
        for receipt in progress.confirmed:
            label = f'{receipt.section_id} · 回执 #{receipt.receipt_id}'
            parts.append(f'<li>{link(receipt_url(receipt.operation_id), label)}</li>')
        results = ''.join(parts)
        return page(f'{document} · 已读完', (
            f'{heading}<p>已确认 {len(progress.confirmed)} 节。</p><ol>{results}</ol>'
        ))
    section = progress.next_section
    return page(f'{document} · 逐节跟读', (
        f'{heading}<p>已确认 {len(progress.confirmed)} 节。</p>{section_card(section)}'
        f'<form id="finish" method="post" action="/reading/{session_id}/finish">'
        f'{hidden("release_id", progress.release_id)}{hidden("section_id", section.section_id)}'
        f'{hidden("operation_id", uuid4().hex)}'
        '<button>读完本节</button></form>'
    ))


def handle_start_form(db, form):
    release_id = form_number(form.get('release_id'), '发行号')
    session = start_session(db, release_id)
    return session


def handle_finish_form(db, session_id, form):
    receipt = confirm_section(
        db, session_id, form_number(form.get('release_id'), '所见发行号', failure=409),
        form.get('section_id'), form.get('operation_id'),
    )
    return _receipt_page(receipt)


def render_receipt_page(db, operation_id):
    return _receipt_page(require_receipt(db, operation_id))


def _receipt_page(receipt):
    return page(f'读完回执 #{receipt.receipt_id}', (
        '<p>已受理读完确认。</p><dl>'
        f'<dt>办理号</dt><dd>{e(receipt.operation_id)}</dd>'
        f'<dt>读程</dt><dd>#{receipt.session_id}</dd>'
        f'<dt>发行</dt><dd>#{receipt.release_id}</dd>'
        f'<dt>节位</dt><dd>{e(receipt.section_id)}</dd></dl>'
        f'<p>{link(f"/reading/{receipt.session_id}", "继续原读程")}</p>'
        f'<p>{link(receipt_url(receipt.operation_id), "本次回执链接")}</p>'
    ))
