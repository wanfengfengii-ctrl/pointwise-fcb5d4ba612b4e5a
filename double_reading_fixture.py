import argparse
import json
import os
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from app.release.server import main as serve_gallery
from tests.support import Site, load_sample, operation_path, save_programme, sign_programme


@dataclass(frozen=True)
class GalleryFixture:
    hall: Site
    desks: dict[str, Site]
    release: dict
    exchange: Path


@contextmanager
def open_gallery_fixture():
    with TemporaryDirectory() as directory, ExitStack() as stack:
        root = Path(directory)
        hall = stack.enter_context(Site(root / "hall.sqlite3"))
        desks = {desk: stack.enter_context(Site(root / f"desk-{desk}.sqlite3")) for desk in ("A", "B")}
        sample = load_sample()
        sample["plan"] = sample["plan"][:2]
        _, draft = save_programme(hall, sample)
        _, _, release = sign_programme(hall, draft)
        exchange = root / "exchange"
        exchange.mkdir()
        yield GalleryFixture(hall, desks, release, exchange)


def write_file(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def carry_files(paths, destination):
    destination.mkdir(parents=True, exist_ok=True)
    carried = []
    for path in paths:
        target = destination / path.name
        copyfile(path, target)
        carried.append(target)
    return carried


def read_files(paths):
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


def check_fixture():
    with open_gallery_fixture() as fixture:
        hall, release = fixture.hall, fixture.release
        release_path = "/api/releases/{release_id}".format(**release)
        assert [section["section_id"] for section in release["sections"]] == ["s2", "s1"]
        start = hall.request("/exhibits/ferry").form("start")
        reading = hall.submit(start, status=200)
        finish = reading.form("finish")
        hall.submit(finish, status=200)
        receipt_path = operation_path(finish.fields["operation_id"])
        receipt = hall.get_json(receipt_path)
        hall.stop()
        for desk in fixture.desks.values():
            desk.restart()
            desk.get_json(release_path, status=404)
        release_file = write_file(fixture.exchange / "release.json", release)
        receipt_file = write_file(fixture.exchange / "receipt.json", receipt)
        copies = carry_files([receipt_file, release_file, receipt_file], fixture.exchange / "arrival")
        assert read_files(copies) == [receipt, release, receipt]
        hall.start()
        assert hall.get_json(release_path) == release
        assert hall.get_json(receipt_path) == receipt
        print(json.dumps({"sections": [item["title"] for item in release["sections"]],
                          "ordinary_receipt": receipt,
                          "files_in_delivery_order": [item.name for item in copies]}, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description="双桌复读演练夹具")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--host", choices=["127.0.0.1"], default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--database", default=os.environ.get("POINTWISE_GALLERY_DB", "gallery.sqlite3"))
    args = parser.parse_args(argv)
    if args.serve:
        return serve_gallery(["--database", args.database, "--port", str(args.port)])
    check_fixture()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
