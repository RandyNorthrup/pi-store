"""The script that writes the list, with apps that exist only here."""

from io import BytesIO
import json
from pathlib import Path
import random
import re
import subprocess

from PIL import Image
import pytest

import refresh
from refresh import Wrong

HERE = Path(__file__).resolve().parent.parent


def git(folder, *words):
    who = ("-c", "user.name=x", "-c", "user.email=x@example.org", "-c", "core.autocrlf=false")
    return subprocess.run(["git", *who, *words], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def app(tmp_path):
    """The code of an app."""
    folder = tmp_path / "racing"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    Image.new("RGB", (900, 600), (200, 30, 30)).save(folder / "cover.png")

    def save(**facts):
        (folder / "pi-home.json").write_text(json.dumps({"name": "Racing", "about": "Fast", "cover": "cover.png", "command": ["python3"], **facts}))
        git(folder, "add", ".")
        git(folder, "commit", "-q", "-m", "x")
        return folder
    return save


ENTRY = {"code": "https://github.com/x/racing", "more": "It is\n fast.", "needs": "a webcam"}


def test_an_app(app, tmp_path):
    (tmp_path / "racing" / "noise").write_bytes(random.Random(1).randbytes(50_000))     # noqa: S311
    folder = app()
    found, cover = refresh.describe(ENTRY, folder, "1.2.0")
    assert found["id"] == "racing" and found["name"] == "Racing" and found["more"] == "It is fast." and found["version"] == "1.2.0"
    assert found["commit"] == git(folder, "rev-parse", "HEAD") and found["date"] > 1e9 and found["size"] > 1000 and found["cover"] == "covers/racing.jpg"
    assert found["packages"] == [] and 40_000 < found["download"] < 80_000
    with Image.open(BytesIO(cover)) as image:
        assert image.size == (512, 512) and image.format == "JPEG"


def test_what_an_app_needs_and_what_is_only_a_cache(app):
    folder = app(packages=["kodi", "libgl1"], data=[".config/racing", ".cache/racing/scores"], cache=[".cache/racing/covers", ".config/racing/tmp"])
    found, _ = refresh.describe(ENTRY, folder, "1.0.0")
    assert found["packages"] == ["kodi", "libgl1"] and "cache" not in found, "Pi Home reads that in the app itself"
    found, _ = refresh.describe(ENTRY, app(data=[".cache/racing"], cache=[".cache/racing"]), "1.0.0")
    assert found["name"] == "Racing", "a cache of its own may be both"


@pytest.mark.parametrize(("facts", "what"), [
    ({"name": ""}, "name"), ({"about": "x" * 81}, "81 letters"), ({"command": "rm"}, "command"), ({"cover": "../secret.png"}, "no picture"), ({"cover": "none.png"}, "no picture"),
    ({"packages": "kodi"}, "packages"), ({"packages": ["kodi-"]}, "packages"), ({"cache": ".cache/racing"}, "cache"), ({"cache": ["/"]}, "cache"), ({"cache": ["."]}, "cache"), ({"cache": [".cache/racing/../.."]}, "cache"),
    ({"cache": [".cache/other"]}, "name of the app"), ({"cache": [".config/racing"], "data": [".config/racing/scores"]}, "remembers"), ({"cache": [".config/racing"], "data": [".config/racing"]}, "remembers"),
])
def test_what_is_not_accepted(app, facts, what):
    with pytest.raises(Wrong, match=what):
        refresh.describe(ENTRY, app(**facts), "1.0.0")


def test_a_small_cover_and_a_strange_name(app):
    folder = app()
    with pytest.raises(Wrong, match="small letters"):
        refresh.describe({**ENTRY, "code": "https://github.com/x/Racing_Game"}, folder, "1.0.0")
    Image.new("RGB", (100, 100)).save(folder / "cover.png")
    with pytest.raises(Wrong, match="256"):
        refresh.describe(ENTRY, folder, "1.0.0")


def test_the_newest_release():
    def release(tag, **facts):
        return {"tag_name": tag, "draft": False, "prerelease": False, **facts}
    assert refresh.newest([release("visuals-1"), release("v1.9.0"), release("v1.10.0"), release("v2.0.0", prerelease=True), release("v3.0", draft=True)]) == ("1.10.0", "v1.10.0")
    with pytest.raises(Wrong, match="no release"):
        refresh.newest([release("visuals-1")])


def test_an_app_with_a_mistake_stays_as_it_was(monkeypatch):
    monkeypatch.setattr(refresh, "ask", lambda _path: [])
    before = {"racing": {"id": "racing", "name": "Racing", "version": "1.0.0"}}
    apps, covers, troubles = refresh.collect([ENTRY, {"code": "https://example.org/x"}, {**ENTRY, "code": "https://github.com/x/new"}], before)
    assert apps == [before["racing"]] and not covers and len(troubles) == 3


def test_the_same_version_is_no_news(monkeypatch, app):
    folder = app()
    monkeypatch.setattr(refresh, "ask", lambda _path: [{"tag_name": "v1.0.0", "draft": False, "prerelease": False}])
    real, sizes = refresh.git, iter((5000, 6000))
    monkeypatch.setattr(refresh, "git", lambda place, *words: real(place, "clone", "-q", str(folder), "app") if words[0] == "clone" else real(place, *words))
    monkeypatch.setattr(refresh, "packed", lambda _folder: next(sizes))
    first, _, _ = refresh.collect([ENTRY], {})
    second, _, _ = refresh.collect([ENTRY], {"racing": first[0]})
    assert first == second and first[0]["download"] == 5000


def test_the_list_fits_to_the_apps_and_to_the_pictures():
    data = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
    entries = json.loads((HERE / "apps.json").read_text(encoding="utf-8"))
    assert data["format"] == refresh.FORMAT
    codes = [app["code"] for app in data["apps"]]
    assert codes == [entry["code"] for entry in entries if entry["code"] in codes], "the order is the one of apps.json"
    for app in data["apps"]:
        assert re.fullmatch(r"[0-9a-f]{40}", app["commit"]) and refresh.TAG.fullmatch(app["version"]) and refresh.ID.fullmatch(app["id"])
        if "cover" in app:
            with Image.open(HERE / app["cover"]) as image:
                assert image.size == (refresh.SIDE, refresh.SIDE)
    assert {file.stem for file in (HERE / "covers").glob("*.jpg")} == {app["id"] for app in data["apps"] if "cover" in app}
    assert refresh.table(data["apps"]) in (HERE / "README.md").read_text(encoding="utf-8")
