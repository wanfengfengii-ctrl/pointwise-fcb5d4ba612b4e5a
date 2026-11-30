import json
from html import escape
from urllib.parse import quote, urlencode


class BusinessError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def identifier(value, label):
    if not isinstance(value, str) or not value.strip():
        raise BusinessError(422, f'{label}须为非空编号。')
    if any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise BusinessError(422, f'{label}包含不可用的字符。')
    return value


def text(value, label):
    if not isinstance(value, str) or value == '':
        raise BusinessError(422, f'{label}须为非空字符串。')
    try:
        value.encode('utf-8')
    except UnicodeError as exc:
        raise BusinessError(422, f'{label}包含无效 Unicode 字符。') from exc
    return value


def number(value, label, *, minimum=1):
    if type(value) is not int or not minimum <= value <= (1 << 63) - 1:
        raise BusinessError(422, f'{label}须为有效整数。')
    return value


def form_number(value, label, *, minimum=1, failure=422):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 19:
        try:
            return number(int(value), label, minimum=minimum)
        except BusinessError:
            pass
    raise BusinessError(failure, f'{label}无效。')


def object_input(value, label):
    if not isinstance(value, dict):
        raise BusinessError(422, f'{label}须为对象。')
    return value


def json_field(form, key, label):
    try:
        return json.loads(form.get(key, ''))
    except (ValueError, RecursionError) as exc:
        raise BusinessError(422, f'{label}须使用有效 JSON。') from exc


def segment_url(value):
    return quote(str(value), safe='')


def desk_path(exhibit_id):
    return f'/desk/exhibits/{segment_url(exhibit_id)}'


def archive_url(release_id):
    return '/desk/archive?' + urlencode({'release_id': release_id})


def receipt_url(operation_id):
    return '/receipts?' + urlencode({'operation_id': operation_id})


def e(value):
    return escape(str(value), quote=True)


def link(url, label):
    return f'<a href="{e(url)}">{e(label)}</a>'


def hidden(name, value):
    return f'<input type="hidden" name="{e(name)}" value="{e(value)}">'


def page(title, body):
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{e(title)} · 河湾社区口述史馆</title>'
        '<link rel="stylesheet" href="/style.css"></head><body>'
        '<header><a href="/">河湾社区口述史馆</a></header>'
        f'<main><h1>{e(title)}</h1>{body}</main></body></html>'
    )


def citation_label(ref):
    return f'{ref.interview_id} / r{ref.revision} / {ref.segment_id}'


def section_card(section):
    citations = ''.join(f'<li>{e(citation_label(ref))}</li>' for ref in section.citations)
    return (
        f'<section data-section="{e(section.section_id)}"><h2>{e(section.title)}</h2>'
        f'<pre class="evidence">\n{e(section.body)}</pre>'
        f'<p class="position">正文码点区间 [{section.start}, {section.end})</p>'
        f'<h3>证言出处</h3><ol>{citations}</ol></section>'
    )
