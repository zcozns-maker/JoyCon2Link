"""JoyCon2Link: user-space BLE Joy-Con 2 input for Windows 10."""

__version__ = "0.2.6.dev3"


def product_name(version: str = __version__) -> str:
    channel = "Stable" if all(part.isdigit() for part in version.split(".")) else "Preview"
    return f"JC2L {channel} {version}"
