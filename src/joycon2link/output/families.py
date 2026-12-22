"""Translation policy for admitted virtual targets. No changes to native input."""
from joycon2link.input.legends import detect

TYPES = {"jc2":"Joy-Con 2 / USB grip", "jc1":"Joy-Con", "switch":"Switch Pro",
         "cube":"GameCube", "ds3":"DualShock 3", "ds4":"DualShock 4",
         "dualsense":"DualSense", "xbox":"Xbox", "x360":"Xbox 360",
         "generic":"Other controllers"}
OPTIONS = ("auto", "xbox360", "ds4", "legacy")


def family(row):
    if row.get("model") in ("left","right"):
        return "jc1" if row.get("source") == "hid" or row.get("product") in (0x2006,0x2007) else "jc2"
    if row.get("vendor") == 0x054c and row.get("product") == 0x0268:
        return "ds3"
    if row.get("kind") == "ds4" and not row.get("vendor"):
        return "ds4"
    return detect(row)


def resolve(key, rules, fallback):
    if fallback == "none":
        return "none"
    mode = rules.get(key, "auto")
    if mode == "legacy":
        return fallback
    if mode in ("ds4","xbox360"):
        return mode
    if fallback in ("both", "ds4") and key not in rules:
        return fallback
    return "ds4" if key in ("ds3","ds4","dualsense") else "xbox360"

