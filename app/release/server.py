import argparse
import json
import re
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, is_dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from app.editorial.desk import handle_draft_form, render_draft_page
from app.editorial.drafts import save_draft
from app.editorial.history import get_current_draft, get_draft_version, initialize_drafts
from app.proof.compose import compose_proof
from app.proof.lookup import get_approval, get_proof, initialize_proofs, list_approvals
from app.proof.pages import handle_approval_form, handle_compose_form, render_proof_page
from app.proof.review import approve_proof
from app.reading.advance import confirm_section
from app.reading.pages import handle_finish_form, handle_start_form, render_reading_page, render_receipt_page
from app.reading.progress import get_progress
from app.reading.receipts import initialize_receipts, require_receipt
from app.reading.session import initialize_sessions, start_session
from app.release.catalog import initialize_catalog
from app.release.desk import handle_publish_form, render_archive_page, render_signing_page
from app.release.entry import exhibit_title, render_public_entry, resolve_public_entry
from app.release.publish import publish_release
from app.release.readback import get_release, initialize_releases
from app.shared import BusinessError, desk_path, e, form_number, identifier, link, object_input, page, segment_url
from app.sources.desk import handle_intake_form, render_intake_page, render_revision_page
from app.sources.intake import intake_interview
from app.sources.lookup import get_revision
from app.sources.revisions import initialize_sources


MAX_BODY_BYTES = 1024 * 1024
STYLESHEET = Path(__file__).resolve().parents[1] / 'style.css'


@dataclass(frozen=True)
class Response:
    status: int
    content_type: str
    body: bytes
    location: str | None = None


def open_database(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def run_transaction(db, work, *, write=False):
    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
    try:
        result = work()
        db.commit()
        return result
    except BaseException:
        db.rollback()
        raise


def initialize_database(path):
    def initialize(db):
        initialize_sources(db)
        initialize_drafts(db)
        initialize_proofs(db)
        initialize_releases(db)
        initialize_catalog(db)
        initialize_sessions(db)
        initialize_receipts(db)

    with closing(open_database(path)) as db:
        run_transaction(db, lambda: initialize(db), write=True)


def _html(body, status=200):
    return Response(status, 'text/html; charset=utf-8', body.encode('utf-8'))


def _json(value, status=200):
    def encode(item):
        if is_dataclass(item):
            return asdict(item)
        raise TypeError(f'Unsupported response value: {type(item).__name__}')

    body = json.dumps(value, default=encode, ensure_ascii=False).encode('utf-8')
    return Response(status, 'application/json; charset=utf-8', body)


def _params(encoded):
    try:
        values = parse_qs(encoded, keep_blank_values=True, strict_parsing=True,
                          errors='strict', max_num_fields=64)
    except ValueError as exc:
        raise BusinessError(422, '表单或查询参数格式有误。') from exc
    if any(len(entries) != 1 for entries in values.values()):
        raise BusinessError(422, '同一表单字段只能提交一个值。')
    return {key: entries[0] for key, entries in values.items()}


def _record_number(value):
    return form_number(value, '记录编号', failure=404)


def _home(exhibit_id):
    work = desk_path(exhibit_id)
    current = f'/exhibits/{segment_url(exhibit_id)}'
    return page('口述史展文工作台', (
        '<form id="select-exhibit" method="get" action="/">'
        '<label for="exhibit_id">展文号</label>'
        f'<input id="exhibit_id" name="exhibit_id" value="{e(exhibit_id)}" required><button>打开工作台</button></form>'
        f'<nav class="panel" aria-label="办理入口"><h2>{e(exhibit_title(exhibit_id))}</h2><ul>'
        f'<li>{link("/desk/intake", "编辑点收访谈")}</li><li>{link(work + "/draft", "编排工作稿和校样")}</li>'
        f'<li>{link(work + "/sign", "馆员签发")}</li><li>{link(current, "访客跟读入口")}</li></ul></nav>'
        '<form id="lookup-release" method="get" action="/desk/archive">'
        '<label for="release_id">原发行号</label><input id="release_id" name="release_id" required>'
        '<button>查阅发行</button></form>'
        '<form id="lookup-receipt" method="get" action="/receipts">'
        '<label for="operation_id">原办理号</label><input id="operation_id" name="operation_id" required>'
        '<button>查阅回执</button></form>'
    ))


def _api(db, method, parts, data):
    match (method, *parts):
        case ('POST', 'interviews'):
            return _json(intake_interview(db, data.get('interview_id'), data.get('segments')), 201)
        case ('GET', 'interviews', interview, revision):
            return _json(get_revision(db, interview, _record_number(revision)))
        case ('GET', 'exhibits', exhibit, 'draft'):
            return _json(get_current_draft(db, exhibit))
        case ('GET', 'exhibits', exhibit, 'draft', version):
            return _json(get_draft_version(db, exhibit, _record_number(version)))
        case ('POST', 'exhibits', exhibit, 'draft'):
            return _json(save_draft(db, exhibit, data.get('version'), data.get('sections')), 201)
        case ('POST', 'exhibits', exhibit, 'proofs'):
            return _json(compose_proof(db, exhibit, data.get('version')), 201)
        case ('GET', 'proofs', proof_id):
            return _json(get_proof(db, _record_number(proof_id)))
        case ('GET', 'proofs', proof_id, 'approvals'):
            return _json(list_approvals(db, _record_number(proof_id)))
        case ('POST', 'proofs', proof_id, 'approve'):
            return _json(approve_proof(db, _record_number(proof_id)), 201)
        case ('GET', 'approvals', approval_id):
            return _json(get_approval(db, _record_number(approval_id)))
        case ('POST', 'exhibits', exhibit, 'releases'):
            return _json(publish_release(db, exhibit, data.get('approval_id')), 201)
        case ('GET', 'exhibits', exhibit, 'current'):
            return _json(resolve_public_entry(db, exhibit))
        case ('GET', 'releases', release_id):
            return _json(get_release(db, _record_number(release_id)))
        case ('POST', 'reading'):
            session = start_session(db, data.get('release_id'))
            return _json(get_progress(db, session.session_id), 201)
        case ('GET', 'reading', session_id):
            return _json(get_progress(db, _record_number(session_id)))
        case ('POST', 'reading', session_id, 'confirm'):
            return _json(confirm_section(
                db, _record_number(session_id), data.get('release_id'),
                data.get('section_id'), data.get('operation_id'),
            ))
        case ('GET', 'receipts', operation_id):
            return _json(require_receipt(db, operation_id))
        case _:
            raise BusinessError(404, '找不到该接口。')


def dispatch_request(db, method, target, payload=None):
    url = urlsplit(target)
    parts = tuple(unquote(part, errors='strict') for part in url.path.removeprefix('/').split('/'))
    if url.path == '/':
        parts = ()
    data = {} if payload is None else object_input(payload, '请求正文')
    query = _params(url.query)
    if parts[:1] == ('api',):
        return _api(db, method, parts[1:], data)

    match (method, *parts):
        case ('GET',):
            return _html(_home(identifier(query.get('exhibit_id', 'ferry'), '展文号')))
        case ('GET', 'style.css'):
            return Response(200, 'text/css; charset=utf-8', STYLESHEET.read_bytes())
        case ('GET', 'desk', 'intake'):
            return _html(render_intake_page())
        case ('POST', 'desk', 'intake'):
            return _html(handle_intake_form(db, data), 201)
        case ('GET', 'desk', 'sources', interview, revision):
            return _html(render_revision_page(db, interview, _record_number(revision)))
        case ('GET', 'desk', 'exhibits', exhibit, 'draft'):
            return _html(render_draft_page(db, exhibit))
        case ('POST', 'desk', 'exhibits', exhibit, 'draft'):
            return _html(handle_draft_form(db, exhibit, data), 201)
        case ('POST', 'desk', 'exhibits', exhibit, 'compose'):
            return _html(handle_compose_form(db, exhibit, data), 201)
        case ('GET', 'desk', 'proofs', proof_id):
            return _html(render_proof_page(db, _record_number(proof_id)))
        case ('POST', 'desk', 'proofs', proof_id, 'approve'):
            return _html(handle_approval_form(db, _record_number(proof_id)), 201)
        case ('GET', 'desk', 'exhibits', exhibit, 'sign'):
            return _html(render_signing_page(db, exhibit, query.get('approval_id', '')))
        case ('POST', 'desk', 'exhibits', exhibit, 'sign'):
            return _html(handle_publish_form(db, exhibit, data), 201)
        case ('GET', 'desk', 'archive'):
            return _html(render_archive_page(db, _record_number(query.get('release_id'))))
        case ('GET', 'exhibits', exhibit):
            return _html(render_public_entry(db, exhibit))
        case ('POST', 'reading'):
            session = handle_start_form(db, data)
            return Response(303, 'text/html; charset=utf-8', b'', f'/reading/{session.session_id}')
        case ('GET', 'reading', session_id):
            return _html(render_reading_page(db, _record_number(session_id)))
        case ('POST', 'reading', session_id, 'finish'):
            return _html(handle_finish_form(db, _record_number(session_id), data))
        case ('GET', 'receipts'):
            return _html(render_receipt_page(db, query.get('operation_id', '')))
        case _:
            raise BusinessError(404, '找不到该页面。')


def _error_response(target, error):
    if target.startswith('/api/'):
        return _json({'status': error.status, 'message': error.message}, error.status)
    recovery = link('/', '回到工作台')
    reading = re.fullmatch(r'/reading/([0-9]+)/finish', target.partition('?')[0])
    if reading:
        recovery = link(f'/reading/{reading[1]}', '回到原读程')
    return _html(page(f'办理结果 · {error.status}', (
        f'<p class="error">{e(error.message)}</p><p>{recovery}</p>'
    )), error.status)


class GalleryHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._serve('GET')

    def do_POST(self):
        self._serve('POST')

    def log_message(self, format, *args):
        if not self.server.quiet:
            super().log_message(format, *args)

    def _payload(self):
        length = form_number(self.headers.get('Content-Length'), '请求长度', minimum=0)
        if length > MAX_BODY_BYTES:
            raise BusinessError(413, '请求正文超过 1 MiB。')
        media = self.headers.get_content_type()
        expected = 'application/json' if self.path.startswith('/api/') else 'application/x-www-form-urlencoded'
        if media != expected:
            raise BusinessError(415, f'请使用 {expected} 提交。')
        body = self.rfile.read(length).decode('utf-8')
        if expected == 'application/json':
            try:
                return object_input(json.loads(body), '请求正文')
            except (ValueError, RecursionError) as exc:
                raise BusinessError(422, '请求正文须为有效 JSON。') from exc
        return _params(body)

    def _serve(self, method):
        try:
            payload = self._payload() if method == 'POST' else None
            with closing(open_database(self.server.database_path)) as db:
                response = run_transaction(
                    db, lambda: dispatch_request(db, method, self.path, payload), write=(method == 'POST'),
                )
        except BusinessError as exc:
            response = _error_response(self.path, exc)
        except (UnicodeError, ValueError):
            response = _error_response(self.path, BusinessError(422, '请求编码或地址格式有误。'))
        try:
            self.send_response(response.status)
            self.send_header('Content-Type', response.content_type)
            self.send_header('Content-Length', str(len(response.body)))
            self.send_header('Cache-Control', 'no-store')
            if response.location:
                self.send_header('Location', response.location)
            self.end_headers()
            self.wfile.write(response.body)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True


class GalleryServer(ThreadingHTTPServer):
    def __init__(self, database_path, port, quiet):
        self.database_path = database_path
        self.quiet = quiet
        super().__init__(('127.0.0.1', port), GalleryHandler)


def make_server(database_path, port=8000, *, quiet=False):
    initialize_database(database_path)
    return GalleryServer(database_path, port, quiet)


def main(argv=None):
    parser = argparse.ArgumentParser(description='河湾口述史馆本机网页工作台')
    parser.add_argument('--database', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args(argv)
    with make_server(args.database, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
