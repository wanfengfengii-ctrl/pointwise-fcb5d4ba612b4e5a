# 河湾社区口述史馆跟读台

编辑点收有序访谈证言，编务引用固定原段编排展节，馆员按实际看到的校样批准并签发。访客从发行入口开读程，看到逐节原文与出处。值班员凭发行号或办理号回查。

## 运行

使用 Python 3.11 标准库。从项目根目录运行下列命令，再打开 `http://127.0.0.1:8000/`。工作库放在本机临时目录，重用数据库路径即可继续办理。服务限定环回访问，首页提供各工作页面。

```sh
python3 -B -m app.release.server --database /tmp/riverbank-gallery.sqlite3 --port 8000
```

完整正常回归使用平台在物化时提供的入口。也可直接用 `python3 -B -m unittest discover -v` 运行相同的测试包。演示用临时库和环回 HTTP，输入来自 `samples/ferry.json`。

```sh
python3 -B check_project.py
python3 -B -m tests.support
```

## 一天的办理

1. 在点收页输入访谈号及样例的 `interview.segments` 数组。确认页给出原修订号和各段的引用定位。
2. 在《渡口》的编稿页按 s2、s1、s3 的顺序保存。每节填写 `section_id`、`title`、`citations`。`citations` 数组每项填 `interview_id`、正整数 `revision` 和 `segment_id`。样例的 s3 先引乙段，再引甲段。
3. 从现稿生成校样。核对三个区间 `[0,4)`、`[6,10)`、`[12,21)` 及 s3 的两个出处。节内连接用一个换行，节间用两个换行，区间从零起算、左闭右开，单位为 Unicode 码点。标题和界面文字不占正文位置。
4. 从校样页提交批准，再沿批准号链接打开签发页并签发。首页的公开入口随本次签发更新，原号可在发行查阅页使用。
5. 从公开入口开程。跟读页和每次确认结果都提供返回原读程的链接。打开页面不登记确认，按下“读完本节”才受理。完成页按节序列出回执。
6. 编务可另存稿版并再次走校样、批准和签发。公开入口取最新签发，既有读程继续原发行。旧确认表单可重投并复领原编号，值班员也可按办理号查阅。

## JSON 接口

POST 接收 UTF-8 `application/json` 对象。除读完成功统一为 200，登记、保存、生成、批准、签发和开程成功返回 201。GET 返回 200。页面表单使用相同业务规则。

| 方法及路径 | 输入与结果 |
| --- | --- |
| `POST /api/interviews` | `{interview_id, segments: [{segment_id, body}]}`，返回固定访谈修订及有序证言 |
| `GET /api/interviews/{interview_id}/{revision}` | 原访谈修订与段文 |
| `GET /api/exhibits/{exhibit_id}/draft` | 当前工作稿，无工作稿时 `version` 为 0 |
| `GET /api/exhibits/{exhibit_id}/draft/{version}` | 已保存的指定稿版 |
| `POST /api/exhibits/{exhibit_id}/draft` | `{version, sections: [{section_id, title, citations}]}`，返回新稿版。重新编排时提交完整节序 |
| `POST /api/exhibits/{exhibit_id}/proofs` | `{version}`，返回含全篇正文、逐节位置及出处的固定校样 |
| `GET /api/proofs/{proof_id}` | 原校样 |
| `POST /api/proofs/{proof_id}/approve` | `{}`，按路径指定校样批准并返回批准号 |
| `GET /api/proofs/{proof_id}/approvals` | 原校样的批准记录 |
| `GET /api/approvals/{approval_id}` | 批准对应的校样号 |
| `POST /api/exhibits/{exhibit_id}/releases` | `{approval_id}`，返回固定发行并切换目录 |
| `GET /api/exhibits/{exhibit_id}/current` | 当前发行 |
| `GET /api/releases/{release_id}` | 按原号查固定发行 |
| `POST /api/reading` | `{release_id}`，返回新读程及首节 |
| `GET /api/reading/{session_id}` | 原发行绑定、下一节及有序回执，完成时 `next_section` 为 `null` |
| `POST /api/reading/{session_id}/confirm` | `{release_id, section_id, operation_id}`，首次受理或按原参复领 |
| `GET /api/receipts/{operation_id}` | 原办理及回执 |

路径中的文本编号按 URL 段编码，发出的链接已编码。表单和 JSON 请求体上限为 1 MiB。工作稿可保存空节序，生成校样时须编入至少一节，已填写的节须有出处。422 表示输入、引用或组稿条件不符。409 表示稿版、批准或读程资格冲突。404 表示未知记录或公开入口。错节、串发行、同号改参等退回保留既有回执。编号由服务或浏览器生成，续办以实际返回的编号为准。

SQLite 按状态归属初始化。写请求在同一事务内核验和登记，重复启动保留用户工作及历史。样例由演示或编辑显式提交。
