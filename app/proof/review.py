from app.editorial.history import get_current_draft
from app.proof.lookup import get_proof, store_approval
from app.shared import BusinessError


def approve_proof(db, proof_id):
    proof = get_proof(db, proof_id)
    if get_current_draft(db, proof.exhibit_id).version != proof.version:
        raise BusinessError(409, '校样对应旧稿版，请从现稿重新生成并审阅。')
    return store_approval(db, proof.proof_id)
