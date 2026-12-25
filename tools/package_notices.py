"""Stage attribution for the selected desktop build in a fresh directory."""
import argparse
from importlib import metadata
from pathlib import Path
import shutil
import sys
import sysconfig
import tomllib

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def dependencies(platform):
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    pending = [*config["dependencies"], *config["optional-dependencies"][platform], "pyinstaller"]
    seen = set()
    while pending:
        req = Requirement(pending.pop())
        if req.marker and not req.marker.evaluate():
            continue
        key = canonicalize_name(req.name)
        if key in seen:
            continue
        seen.add(key)
        dist = metadata.distribution(key)
        pending.extend(dist.requires or [])
        yield key, dist


def notice_path(path):
    # Keep only wheel metadata notices. Never follow RECORD paths out of the wheel.
    if len(path.parts) < 2 or not path.parts[0].endswith(".dist-info"):
        return None
    if path.is_absolute() or ".." in path.parts or any(":" in s for s in path.parts):
        return None
    if path.parts[1] == "licenses" or path.name.lower().startswith(
        ("license", "licence", "copying", "copyright", "notice", "authors")
    ):
        return Path(*path.parts[1:])
    return None


def stage(destination, platform):
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Use an empty notice staging folder")
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "third_party/qt", destination / "qt")
    candidates = [Path(sys.base_prefix) / "LICENSE.txt",
                  Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
                  ROOT / "build" / ("Python-" + sys.version.split()[0] + "-LICENSE.txt")]
    source = next((path for path in candidates if path.is_file()), None)
    if source is None:
        raise FileNotFoundError("Missing matching Python LICENSE.txt")
    shutil.copyfile(source, destination / "Python-LICENSE.txt")
    rows = [
        "UCL Desktop build dependencies and included notices",
        "Python " + sys.version.split()[0] + " https://www.python.org/",
        "Includes build tools and transitive requirements. Some modules may be omitted by freezing.",
        "Qt license texts from https://github.com/qt/qtbase/tree/v6.8.3/LICENSES",
        "License alternatives supplied by upstream do not establish a commercial entitlement.",
        "",
    ]
    for key, dist in sorted(dependencies(platform)):
        count = 0
        for file in dist.files or ():
            rel = notice_path(file)
            if rel is None:
                continue
            target = destination / key / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(file.locate(), target)
            count += 1
        if key == "pyserial" and dist.version == "3.5" and not count:
            target = destination / key / "LICENSE.txt"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "third_party/pyserial-3.5-LICENSE.txt", target)
            count = 1
        summary = f"{count} notice files" if count else "REVIEW - no wheel notice files"
        expression = dist.metadata.get("License-Expression", "")
        if (key in {"pyside6", "shiboken6"} or key.startswith("pyside6-")) and (
            "LGPL-3.0-only" in expression and "GPL-3.0-only" in expression
        ):
            summary = (f"{count} wheel notices, see qt/LGPL-3.0-only.txt and qt/GPL-3.0-only.txt "
                       "for upstream license texts, https://code.qt.io/cgit/pyside/pyside-setup.git/")
        rows.append(f"{key} {dist.version} {expression} https://pypi.org/project/{key}/{dist.version}/  {summary}")
    (destination / "INDEX.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("platform", choices=("win", "linux"))
    args = parser.parse_args()
    stage(args.destination, args.platform)
