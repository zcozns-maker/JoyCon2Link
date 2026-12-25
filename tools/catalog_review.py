"""Review upstream SDL and SDL_GameControllerDB data without altering the pinned snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from joycon2link.controller_db import parse, mappings, references, hardware_index
from import_sdl_devices import records


def report(database, joystick, controllers):
    pinned = ROOT / "core/catalog"
    manifest = json.loads((pinned / "source.json").read_text(encoding="utf8"))
    for entry in (manifest, manifest["devices"]):
        if hashlib.sha256((pinned / entry["file"]).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Unexpected changes to the pinned catalog")
    old = {r.line for r in mappings()}
    new = {r.line for r in parse(database.splitlines())}
    before = {(r.hardware_id, r.family, r.name, r.source) for r in references()}
    after = set(records(joystick, controllers))
    if len(new) < len(old) * .9 or len(after) < len(before) * .9:
        raise ValueError("Unexpected upstream format or large removal. Review before importing.")
    return {"mappings": {"added": len(new-old), "removed": len(old-new)},
            "devices": {"added": len(after-before), "removed": len(before-after)},
            "pinned_index": len(hardware_index())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("database", "joystick", "controllers", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = report(*(p.read_text(encoding="utf-8-sig") for p in
                      (args.database, args.joystick, args.controllers)))
    args.output.mkdir(exist_ok=True, parents=True)
    summary = json.dumps(result, indent=2)
    print(summary)
    (args.output / "changes.json").write_text(summary, encoding="utf8")
    # Export only the reviewed bindings, never unreviewed upstream content.
    with (args.output / "capabilities.jsonl").open("w", encoding="utf8") as out:
        for row in mappings():
            print(json.dumps(dict(guid=row.guid, name=row.name, platform=row.platform,
                                  hardware_id=row.hardware_id, controls=sorted(row.controls),
                                  features=row.features, evidence="SDL_GameControllerDB mapping")), file=out)


if __name__ == "__main__":
    main()
