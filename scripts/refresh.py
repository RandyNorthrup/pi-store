#!/usr/bin/env python3
"""Look at the newest release of every app in apps.json, and write what Pi Home reads: catalog.json, covers/ and the table in the README.

    python scripts/refresh.py            write them
    python scripts/refresh.py --check    only tell whether something is new

A release is a tag such as v1.2.0 with a release on GitHub. The list names the
exact commit behind it, so nobody can change afterwards what a Raspberry Pi gets.
"""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
FORMAT = 1              # Pi Home refuses a list with another number
SIDE = 512              # pixels of a cover
CODE = re.compile(r"https://github\.com/([\w-][\w.-]*/([\w-][\w.-]*))")
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
PACKAGE = re.compile(r"[a-z0-9][a-z0-9+.-]*[a-z0-9+]")          # these two are the same as in Pi Home (pi_home/apps.py)
PLACE = re.compile(r"\.\w[\w.-]*(/\w[\w .-]*)*")
TAG = re.compile(r"v?(\d{1,4}(?:\.\d{1,4}){1,3})")
BEGIN, END = "<!-- apps -->", "<!-- end of apps -->"


class Wrong(Exception):
    """An app that cannot be in the store like this."""


def ask(path):
    """A question to GitHub."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "pi-store"}
    if os.environ.get("GITHUB_TOKEN"):  # the one that every action has. It allows more questions in an hour
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    request = urllib.request.Request(f"https://api.github.com/{path}", headers=headers)  # noqa: S310
    with urllib.request.urlopen(request, timeout=30) as answer:  # noqa: S310
        return json.load(answer)


def git(folder, *words):
    return subprocess.run(["git", *words], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603, S607


def newest(releases):
    """(version, tag) of the newest release that is meant for everyone."""
    found = [(tuple(map(int, match[1].split("."))), match[1], release["tag_name"]) for release in releases
             if not release["draft"] and not release["prerelease"] and (match := TAG.fullmatch(release["tag_name"]))]
    if not found:
        raise Wrong("there is no release with a tag such as v1.0.0")
    return max(found)[1:]


def words(value, what, most):
    if not isinstance(value, str) or not value.strip():
        raise Wrong(f"{what} is missing")
    value = " ".join(value.split())
    if len(value) > most:
        raise Wrong(f"{what} has {len(value)} letters, but only {most} are shown")
    return value


def names(facts, what, pattern):
    """A list in pi-home.json, which may be missing."""
    value = facts.get(what, [])
    if not isinstance(value, list) or not all(isinstance(one, str) and pattern.fullmatch(one) for one in value):
        raise Wrong(f"{what} has to be a list of proper names")
    return value


def check_places(facts):
    """Pi Home may empty a cache at any time, so nothing that an app remembers may be in there. Pi Home itself leaves out what is wrong here, and nobody would notice."""
    kept, name = names(facts, "data", PLACE), re.findall(r"[^\W_]+", str(facts.get("name", "")).lower())
    for path in names(facts, "cache", PLACE):
        if not all(word in path.lower() for word in name):
            raise Wrong(f"the cache {path} does not have the name of the app in its own")
        if any(f"{other}/".startswith(f"{path}/") and not (path == other and path.startswith(".cache/")) for other in kept):
            raise Wrong(f"the cache {path} has something in it that the app remembers")


def packed(folder):
    """About how many bytes come over the network: what Git has got."""
    facts = dict(line.split(": ") for line in git(folder, "count-objects", "-v").splitlines())
    return 1024 * (int(facts["size"]) + int(facts["size-pack"]))


def picture(file):
    """A cover as a small square JPEG."""
    with Image.open(file) as image:
        side = min(image.size)
        if side < 256:
            raise Wrong("the cover has to be at least 256 pixels wide")
        left, top = (image.width - side) // 2, (image.height - side) // 2
        out = BytesIO()
        image.convert("RGB").resize((SIDE, SIDE), Image.Resampling.LANCZOS, (left, top, left + side, top + side)).save(out, "JPEG", quality=88, optimize=True)
        return out.getvalue()


def describe(entry, folder, version):
    """(what the list says about an app, its cover or None) from its code."""
    number = CODE.fullmatch(entry["code"])[2]
    if not ID.fullmatch(number):
        raise Wrong("the name of its repository may only have small letters, digits and minus signs")
    file, facts = folder / "pi-home.json", {}
    if file.exists():
        facts = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(facts.get("command"), list) or not all(isinstance(word, str) for word in facts["command"]):
            raise Wrong("pi-home.json has no command")
        check_places(facts)
        facts["packages"] = names(facts, "packages", PACKAGE)
    elif "name" not in entry:
        raise Wrong("it has no pi-home.json")
    facts = {**facts, **entry}
    commit, date = git(folder, "log", "-1", "--format=%H %ct").split()
    found = {
        "id": number, "name": words(facts.get("name"), "the name", 40), "about": words(facts.get("about"), "the line about it", 80),
        **({"more": words(entry["more"], "the text about it", 400)} if "more" in entry else {}),
        **({"needs": words(entry["needs"], "what it needs", 100)} if "needs" in entry else {}),
        "code": entry["code"], "version": version, "commit": commit, "date": int(date),
        "size": sum(int(line.split()[3]) for line in git(folder, "ls-tree", "-r", "-l", "HEAD").splitlines() if line.split()[3].isdecimal()),
        "download": packed(folder),
        **({"packages": facts["packages"]} if "packages" in facts else {}),
    }
    cover = (folder / facts["cover"]).resolve() if isinstance(facts.get("cover"), str) else None
    if cover is None:
        return found, None
    if not cover.is_relative_to(folder.resolve()) or not cover.is_file():
        raise Wrong(f"there is no picture {facts['cover']}")
    return {**found, "cover": f"covers/{number}.jpg"}, picture(cover)


def table(apps):
    """What the README shows."""
    rows = ["| | App | What it is | Version |", "|---|---|---|---|"]
    for app in apps:
        cover = f'<img src="{app["cover"]}" width="96" alt="">' if "cover" in app else ""
        rows.append(f"| {cover} | [**{app['name']}**]({app['code']}) | {app['about']} | {app['version']} |")
    return "\n".join(rows)


def collect(entries, before):
    """The new list, the covers, and what went wrong. An app with a mistake stays as it was."""
    apps, covers, troubles = [], {}, []
    for entry in entries:
        place = CODE.fullmatch(entry.get("code", ""))
        if not place:
            troubles.append(f"{entry.get('code')}: this is not a repository on GitHub")
            continue
        try:
            version, tag = newest(ask(f"repos/{place[1]}/releases?per_page=100"))
            with tempfile.TemporaryDirectory() as folder:
                git(folder, "clone", "--quiet", "--depth", "1", "--branch", tag, "--", entry["code"], "app")
                app, cover = describe(entry, Path(folder) / "app", version)
        except (Wrong, OSError, ValueError, subprocess.CalledProcessError) as error:
            troubles.append(f"{place[2]}: {error}")
            app, cover = before.get(place[2]), None
        if app is not None:
            old = before.get(place[2], {})
            if "download" in old and old.get("commit") == app["commit"]:
                app["download"] = old["download"]       # GitHub does not pack it the same way each time, and that is no news
            apps.append(app)
        if cover is not None:
            covers[f"{app['id']}.jpg"] = cover
    return apps, covers, troubles


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only tell whether something is new")
    options = parser.parse_args(arguments)
    file, readme = HERE / "catalog.json", HERE / "README.md"
    before = {app["id"]: app for app in json.loads(file.read_text(encoding="utf-8"))["apps"]} if file.exists() else {}
    apps, covers, troubles = collect(json.loads((HERE / "apps.json").read_text(encoding="utf-8")), before)
    for app in apps:
        old = before.get(app["id"], {}).get("version")
        if before.get(app["id"]) != app:
            print(f"{app['name']}: {old} -> {app['version']}" if old and old != app["version"] else f"{app['name']} {app['version']}")
    for trouble in troubles:
        print(f"::warning::{trouble}" if os.environ.get("GITHUB_ACTIONS") else trouble, file=sys.stderr)
    if not options.check:
        file.write_text(json.dumps({"format": FORMAT, "apps": apps}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        folder = HERE / "covers"
        folder.mkdir(exist_ok=True)
        for name, data in covers.items():
            (folder / name).write_bytes(data)
        for old in folder.glob("*.jpg"):
            if old.stem not in {app["id"] for app in apps}:
                old.unlink()
        text = readme.read_text(encoding="utf-8")
        head, _, rest = text.partition(BEGIN)
        readme.write_text(f"{head}{BEGIN}\n{table(apps)}\n{END}{rest.partition(END)[2]}", encoding="utf-8", newline="\n")
    return 1 if troubles else 0


if __name__ == "__main__":
    sys.exit(main())
