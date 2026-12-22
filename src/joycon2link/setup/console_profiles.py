"""Manual profile candidates, independent of emulator-specific config formats."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    system: str
    apps: tuple[str, ...]
    checks: str
    motion: bool = False


def profile(system, apps, checks, motion=False):
    return Profile(system, tuple(apps.split("|")), checks, motion)


PROFILES = (
    profile("Switch / Switch 2", "Lichii|Eden|Eglantine|Ryujinx", "Verify join and split, tilt per hand, grip buttons and rumble.", True),
    profile("GameCube", "Dolphin", "Test both analog trigger travel and the separate digital click."),
    profile("Wii", "Dolphin", "Test Wii Remote pointing, recenter, shake and Nunchuk movement.", True),
    profile("Wii U", "Cemu", "Check GamePad tilt separately from Pro buttons and screen switching.", True),
    profile("PlayStation 2", "PCSX2", "Check pressure-sensitive actions, both sticks and vibration."),
    profile("Multiple systems", "RetroArch", "Test menu hotkeys first, then check per-core overrides."),
    profile("NES / Famicom / FDS", "Mesen|FCEUX", "Check D-pad diagonals, A/B order and pointer if needed."),
    profile("SNES", "Snes9x|bsnes|Mesen", "Check shoulder buttons and player order."),
    profile("Nintendo 64", "RMG|Mupen64Plus|Project64|simple64", "Bind C buttons and Z. Check full stick range and rumble."),
    profile("Game Boy / Color", "SameBoy|mGBA", "Test Select, Start and D-pad diagonals."),
    profile("Game Boy Advance", "mGBA|VBA-M", "Check shoulder buttons and any game-specific tilt controls."),
    profile("Virtual Boy", "Mednafen|Beetle VB", "Map each directional pad separately."),
    profile("DS / DSi", "melonDS|DeSmuME", "Check touch pointer, screen swap and both shoulders."),
    profile("3DS", "Azahar", "Test circle pad, touch and gyro separately.", True),
    profile("PlayStation", "DuckStation|Beetle PSX", "Test analog mode, vibration and stick clicks."),
    profile("PlayStation 3", "RPCS3", "Check Sixaxis, Home and pressure-sensitive actions.", True),
    profile("PlayStation 4", "shadPS4", "Check touchpad and gyro separately from button input.", True),
    profile("PSP", "PPSSPP", "Check analog nub range and menu shortcuts."),
    profile("Vita", "Vita3K", "Test front and rear touch substitutes."),
    profile("Xbox", "xemu|Cxbx-Reloaded", "Map black and white buttons and test analog triggers."),
    profile("Xbox 360", "Xenia|Xenia Canary", "Check player order, triggers and vibration."),
    profile("Master System / Game Gear / Mega Drive / Sega CD", "Genesis Plus GX|PicoDrive", "Check three or six-button layout and Mode."),
    profile("32X", "PicoDrive|ares", "Verify all six face buttons."),
    profile("Saturn", "Mednafen|Kronos|Beetle Saturn", "Test 3D pad mode and triggers."),
    profile("Dreamcast", "Flycast|Redream", "Test analog triggers and accessory slots."),
    profile("NAOMI / Atomiswave", "Flycast", "Verify coin, start and service controls."),
    profile("Atari 2600", "Stella", "Check paddle range and console switches."),
    profile("Atari 5200", "Atari800", "Check keypad and analog centering."),
    profile("Atari 7800", "A7800", "Check both fire buttons."),
    profile("Atari Lynx", "Handy", "Verify rotation and pause."),
    profile("Atari Jaguar", "BigPEmu", "Bind keypad and option buttons."),
    profile("Atari ST", "Hatari", "Check joystick port and mouse switching."),
    profile("PC Engine / TurboGrafx-16 / CD / SuperGrafx", "Beetle PCE|Mednafen", "Check turbo and six-button modes."),
    profile("Neo Geo / CD", "FinalBurn Neo|MAME", "Check four-button arcade order and coin."),
    profile("Neo Geo Pocket", "Mednafen", "Check diagonals and Option."),
    profile("3DO", "Opera", "Check shoulders and play/pause."),
    profile("CD-i", "MAME", "Test pointer and action button combinations."),
    profile("ColecoVision", "MAME", "Check keypad and side buttons."),
    profile("Intellivision", "jzIntv|MAME", "Check disc directions and keypad."),
    profile("WonderSwan / Color", "Mednafen|Beetle Cygne", "Verify rotation and both directional groups."),
    profile("Arcade", "MAME|FinalBurn Neo|TeknoParrot", "Verify coin, start and game-specific pedals, pointer or wheel."),
    profile("Amiga", "Amiberry", "Check joystick ports and mouse."),
    profile("Commodore 64", "VICE", "Check joystick port swap and fire."),
    profile("DOS", "DOSBox Staging", "Calibrate axes in game and test keyboard fallback."),
    profile("MSX", "openMSX", "Check joystick ports and keyboard mapping."),
)


def plan(target, app, player, cfg, rows):
    if app not in target.apps or player not in (1, 2):
        raise ValueError("Unknown target or player")
    direct = app == "Lichii" and cfg.lichii_direct
    steps = [f"{target.system} / {app}    P{player}"]
    live = [r for r in rows if r["connected"]]
    if not live:
        steps.append("No connected UCL input. Wake your controller or check native input separately.")
    if direct:
        steps.append("Lichii Direct selected. Check the matching player in Lichii. Avoid a duplicate virtual binding.")
    else:
        if cfg.lichii_direct:
            steps.append("For virtual output, switch to Manual mode before testing.")
        if cfg.virtual == "none":
            steps.append("Virtual output is off. Enable it or select the native device in the emulator.")
        else:
            names = {"xbox360":"Xbox 360", "ds4":"DS4", "both":"Xbox 360 or DS4 (choose one)"}
            from joycon2link.output.families import family, resolve
            kinds = sorted({resolve(family(r), cfg.translations, cfg.virtual) for r in live})
            description = ", ".join(names.get(k,k) for k in kinds) or "see Settings > Controllers"
            steps.append(f"Configured output: {description}. "
                         f"Bind P{player} in the emulator and verify it by pressing a button.")
        if player == 2:
            steps.append("Confirm two independent outputs. Joined Joy-Cons can share one player.")
        if target.motion:
            if cfg.dsu_enable:
                slots = sorted({r["dsu_slot"] for r in live if r.get("dsu_slot") is not None})
                steps.append(f"If this version accepts DSU, try {cfg.dsu_host}:{cfg.dsu_port}. "
                             "Reported slot IDs: " + (", ".join(map(str, slots)) or "none yet"))
            else:
                steps.append("DSU is disabled. Check available motion providers before testing tilt.")
    steps += [target.checks, "Test wake during play. Check for duplicate inputs with Steam open and closed."]
    return "\n\n".join(steps)
