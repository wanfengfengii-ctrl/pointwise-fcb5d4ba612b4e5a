from app.proof.compose import compose_proof
from app.proof.lookup import get_proof, list_approvals
from app.proof.review import approve_proof
from app.shared import desk_path, e, form_number, link, page, section_card


def render_proof_page(db, proof_id, *, accepted=None):
    proof = get_proof(db, proof_id)
    approvals = list_approvals(db, proof_id)
    draft_path = desk_path(proof.exhibit_id)
    approval_links = ''.join(
        f'<li>{link(f"{draft_path}/sign?approval_id={record.approval_id}", f"批准 {record.approval_id} · 去签发")}</li>'
        for record in approvals
    )
    received = '' if accepted is None else f'<p>已登记批准 <strong>#{accepted}</strong>。</p>'
    cards = ''.join(section_card(section) for section in proof.sections)
    return page(f'校样 #{proof_id}', (
        f'<p>展文 {e(proof.exhibit_id)} · 稿版 v{proof.version}</p>{received}{cards}'
        f'<form id="approve" method="post" action="/desk/proofs/{proof_id}/approve">'
        '<button>批准这份校样</button></form>'
        f'<ul class="link-list">{approval_links}</ul>'
        f'<p>{link(draft_path + "/draft", "返回编稿")}</p>'
    ))


def handle_compose_form(db, exhibit_id, form):
    version = form_number(form.get('version'), '稿版', minimum=0)
    proof = compose_proof(db, exhibit_id, version)
    return render_proof_page(db, proof.proof_id)


def handle_approval_form(db, proof_id):
    approval = approve_proof(db, proof_id)
    return render_proof_page(db, proof_id, accepted=approval.approval_id)
