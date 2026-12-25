"""Check source acknowledgments and verify that release staging kept them intact."""
import argparse
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return path.read_text(encoding="utf-8-sig").strip()


def check(desktop=None, sdk=None):
    errors = []
    credits = read(ROOT / "CREDITS.md").lower()
    core = read(ROOT / "core/CREDITS.md").lower()
    for product in (ROOT, ROOT / "core"):
        if "(CREDITS.md)" not in read(product / "README.md"):
            errors.append(f"Missing credits link in {product.name}")
    for reference in ("ndeadly", "joegec", "thefrano", "nadeflore", "sdl", "qt"):
        if reference not in core:
            errors.append(f"Missing Core reference: {reference}")
    project = tomllib.loads(read(ROOT / "pyproject.toml"))["project"]
    deps = list(project["dependencies"])
    for group in project.get("optional-dependencies", {}).values():
        deps.extend(group)
    for dep in deps:
        name = re.match(r"[\w.-]+", dep).group().lower()
        ref = "pywinrt" if name.startswith("winrt-") else name
        if not re.search(r"(?<![\w.-])" + re.escape(ref) + r"(?![\w-])", credits):
            errors.append(f"Credit dependency: {name}")
    if "Realtek Semiconductor Corporation" not in read(ROOT / "NOTICE"):
        errors.append("Missing Realtek notice")
    if list((ROOT / "firmware").glob("*.bin")):
        read(ROOT / "firmware/LICENCE.rtlwifi_firmware.txt")
    for file in ("JoyCon2Link.spec", "package/Build-0.2.5.ps1", "tools/linux/build.sh"):
        text = read(ROOT / file)
        for name in ("CREDITS.md", "core/CREDITS.md", "LICENSE", "NOTICE"):
            if name not in text:
                errors.append(f"{file} must carry {name}")

    def verify(src, dest):
        if not dest.is_file() or read(src) != read(dest):
            errors.append(f"Missing or outdated: {dest}")

    for root in (desktop, sdk):
        if not root:
            continue
        if root == sdk:
            catalog = root / "share/UCLCore/catalog"
        else:
            catalog = root / "core/catalog"
            if not catalog.is_dir():
                catalog = root / "_internal/core/catalog"
        for name in ("gamecontrollerdb.txt", "source.json", "LICENSE.txt", "devices.txt", "SDL-NOTICES.txt"):
            verify(ROOT / "core/catalog" / name, catalog / name)
    if desktop:
        for name in ("LICENSE", "NOTICE", "CREDITS.md", "core/CREDITS.md"):
            verify(ROOT / name, desktop / name)
        notices = desktop / "third_party"
        if not notices.is_dir():
            notices = desktop / "_internal/third_party"
        for name in ("INDEX.txt", "Python-LICENSE.txt", "qt/GPL-3.0-only.txt", "qt/LGPL-3.0-only.txt"):
            target = notices / name
            if not target.is_file() or not read(target):
                errors.append(f"Missing notice: {target}")
        for name in ("GPL-3.0-only.txt", "LGPL-3.0-only.txt"):
            verify(ROOT / "third_party/qt" / name, notices / "qt" / name)
        if (notices / "INDEX.txt").is_file():
            for line in read(notices / "INDEX.txt").splitlines():
                if "REVIEW" in line:
                    print("::warning::" + line)
        for folder in (desktop, desktop / "_internal"):
            if (folder / "native/SDL3.dll").exists():
                license_file = notices / "SDL3/LICENSE.txt"
                if not license_file.is_file() or not read(license_file):
                    errors.append(f"Missing SDL3 license: {license_file}")
            if list((folder / "firmware").glob("*.bin")):
                file = "firmware/LICENCE.rtlwifi_firmware.txt"
                verify(ROOT / file, folder / file)
    if sdk:
        for name in ("LICENSE", "CREDITS.md", "RESEARCH.md"):
            verify(ROOT / "core" / name, sdk / "share/UCLCore" / name)
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--desktop", type=Path)
    parser.add_argument("--sdk", type=Path)
    args = parser.parse_args()
    problems = check(args.desktop, args.sdk)
    if problems:
        raise SystemExit("\n".join(problems))
    print("UCL and Core attribution checks passed")
