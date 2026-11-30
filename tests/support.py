import json
import unittest
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from app.release.server import make_server


@dataclass
class Form:
    action: str
    fields: dict


class FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = {}
        self.form = None
        self.textarea = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'form':
            self.form = Form(values['action'], {})
            if 'id' in values:
                self.forms[values['id']] = self.form
        elif self.form is not None and 'name' in values:
            name = values['name']
            if tag == 'input':
                self.form.fields[name] = values.get('value', '')
            if tag == 'textarea':
                self.textarea = name
                self.form.fields[name] = ''

    def handle_endtag(self, tag):
        if tag == 'textarea':
            self.textarea = None
        if tag == 'form':
            self.form = None

    def handle_data(self, data):
        if self.textarea is not None:
            self.form.fields[self.textarea] += data


@dataclass(frozen=True)
class Reply:
    status: int
    path: str
    body: str

    def json(self):
        return json.loads(self.body)

    def form(self, name):
        parser = FormParser()
        parser.feed(self.body)
        return parser.forms[name]


class Site:
    def __init__(self, path):
        self.path = path
        self.server = None
        self.thread = None

    def start(self):
        self.server = make_server(self.path, port=0, quiet=True)
        self.thread = Thread(target=self.server.serve_forever)
        self.thread.start()

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.thread.join()
            self.server.server_close()
            self.server = None
            self.thread = None

    def restart(self):
        self.stop()
        self.start()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()

    def request(self, path, data=None, *, json_body=False, status=200):
        uri = f'http://127.0.0.1:{self.server.server_port}{path}'
        headers = {}
        encoded = None
        if data is not None:
            if json_body:
                encoded = json.dumps(data, ensure_ascii=False).encode('utf-8')
                headers['Content-Type'] = 'application/json'
            else:
                encoded = urlencode(data).encode('ascii')
                headers['Content-Type'] = 'application/x-www-form-urlencoded'
        try:
            incoming = urlopen(Request(uri, data=encoded, headers=headers), timeout=5)
        except HTTPError as exc:
            incoming = exc
        with incoming:
            reply = Reply(incoming.status, urlsplit(incoming.url).path, incoming.read().decode('utf-8'))
        if reply.status != status:
            raise AssertionError(f'{path}: expected HTTP {status}, got {reply.status}: {reply.body[:500]}')
        return reply

    def get_json(self, path, *, status=200):
        return self.request(path, status=status).json()

    def post_json(self, path, data, *, status=201):
        return self.request(path, data, json_body=True, status=status).json()

    def submit(self, form, fields=None, *, status=201):
        return self.request(form.action, form.fields | (fields or {}), status=status)


class GalleryTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.site = self.enterContext(Site(Path(directory) / 'test.sqlite3'))
        self.sample = load_sample()
        self.exhibit = self.sample['exhibit_id']
        self.api = f'/api/exhibits/{self.exhibit}'
        self.desk = f'/desk/exhibits/{self.exhibit}'


def load_sample():
    source = Path(__file__).resolve().parents[1] / 'samples' / 'ferry.json'
    return json.loads(source.read_text(encoding='utf-8'))


def plan_sections(sample, revision):
    return [
        {'section_id': item['section_id'], 'title': item['title'], 'citations': [
            {'interview_id': revision['interview_id'], 'revision': revision['revision'], 'segment_id': segment}
            for segment in item['segment_ids']
        ]}
        for item in sample['plan']
    ]


def save_programme(site, sample):
    revision = site.post_json('/api/interviews', sample['interview'])
    base = f"/api/exhibits/{sample['exhibit_id']}"
    draft = site.post_json(base + '/draft', {'version': 0, 'sections': plan_sections(sample, revision)})
    return revision, draft


def sign_programme(site, draft):
    base = f"/api/exhibits/{draft['exhibit_id']}"
    proof = site.post_json(base + '/proofs', {'version': draft['version']})
    approval = site.post_json(f"/api/proofs/{proof['proof_id']}/approve", {})
    release = site.post_json(base + '/releases', {'approval_id': approval['approval_id']})
    return proof, approval, release


def revise_programme(site, sample, old_draft):
    revision = site.post_json('/api/interviews', {
        'interview_id': sample['interview']['interview_id'],
        'segments': [
            {'segment_id': '甲', 'body': '我 到了新码头'},
            {'segment_id': '乙', 'body': '等 新船𠮷'},
        ],
    })
    sections = plan_sections(sample, revision)
    sections[0], sections[1] = sections[1], sections[0]
    return site.post_json(f"/api/exhibits/{old_draft['exhibit_id']}/draft", {
        'version': old_draft['version'], 'sections': sections,
    })


def operation_path(operation_id):
    return '/api/receipts/' + quote(operation_id, safe='')


def demo():
    sample = load_sample()
    with TemporaryDirectory() as directory, Site(Path(directory) / 'demo.sqlite3') as site:
        base = f"/api/exhibits/{sample['exhibit_id']}"
        desk = f"/desk/exhibits/{sample['exhibit_id']}"
        try:
            site.get_json(base + '/current', status=404)
            intake = site.request('/desk/intake').form('intake')
            site.submit(intake, {'interview_id': 'H01', 'segments': json.dumps(sample['interview']['segments'])})
            revision = site.get_json('/api/interviews/H01/1')
            draft = site.request(desk + '/draft').form('draft')
            saved = site.submit(draft, {'sections': json.dumps(plan_sections(sample, revision))})
            proof = site.submit(saved.form('compose'))
            approval = site.submit(proof.form('approve'))
            if '已登记批准' not in approval.body:
                raise AssertionError('签发前未看到批准结果')
            proof_id = int(proof.form('approve').action.split('/')[-2])
            grant, = site.get_json(f'/api/proofs/{proof_id}/approvals')
            signing = site.request(desk + f"/sign?approval_id={grant['approval_id']}").form('sign')
            site.submit(signing)
            release = site.get_json(base + '/current')
            start = site.request(f"/exhibits/{sample['exhibit_id']}").form('start')
            reading = site.submit(start, status=200)
            first = reading.form('finish')
            site.submit(first, status=200)
            receipt = site.get_json(operation_path(first.fields['operation_id']))

            edited = revise_programme(site, sample, site.get_json(base + '/draft'))
            _, _, replacement = sign_programme(site, edited)
            site.restart()
            observed = site.get_json('/api' + reading.path)
            if observed['next_section']['body'] != '我 到了' or observed['release_id'] != release['release_id']:
                raise AssertionError('重开的读程没有沿用原版第二节')
            site.submit(first, status=200)
            if site.get_json(operation_path(first.fields['operation_id'])) != receipt:
                raise AssertionError('原参复领变更了原回执')
            for _ in range(2):
                remaining = site.request(reading.path).form('finish')
                site.submit(remaining, status=200)
            complete = site.get_json('/api' + reading.path)
            archive = site.get_json(f"/api/releases/{release['release_id']}")
            intervals = [[item['start'], item['end']] for item in archive['sections']]
            if intervals != [[0, 4], [6, 10], [12, 21]]:
                raise AssertionError(f'原发行位置错误：{intervals}')
            if complete['next_section'] is not None or len(complete['confirmed']) != 3:
                raise AssertionError('原读程未逐节完成')
            if site.get_json(base + '/current') != replacement or archive != release:
                raise AssertionError('入口或发行原档不符')
            print(json.dumps({
                'archive': archive, 'current_release_id': replacement['release_id'],
                'resumed_section': observed['next_section'], 'completed': complete['confirmed'],
                'reclaimed_receipt_id': receipt['receipt_id'],
            }, ensure_ascii=False))
        except AssertionError as exc:
            raise SystemExit(str(exc)) from exc


if __name__ == '__main__':
    demo()
