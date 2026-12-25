"""UCL (Universal Controller Link). The joycon2link namespace preserves compatibility."""

__version__ = "0.2.6.dev13"


def product_name(version: str = __version__) -> str:
    channel = "Stable" if all(part.isdigit() for part in version.split(".")) else "Preview"
    return f"UCL {channel} {version}"
