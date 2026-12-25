"""DairyMitra branding asset loader and derived brand palette constants.

Uses owner-supplied transparent RGBA artwork placed in `assets/branding/`.
Never falls back to the legacy milk-glass emoji as final application branding.
"""

import base64
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BRANDING_DIR = PROJECT_ROOT / "assets" / "branding"
LOGO_PATH = BRANDING_DIR / "dairymitra-logo.png"
MARK_PATH = BRANDING_DIR / "dairymitra-mark.png"
FAVICON_PATH = BRANDING_DIR / "dairymitra-favicon.png"

# Palette derived directly from DairyMitra Smart Dairy Logo.png (RGBA)
BRAND_NAVY = "#022A55"
BRAND_GREEN = "#165D1B"
BRAND_GREEN_BRIGHT = "#249614"
BRAND_BLUE = "#045A96"
BRAND_TEAL = "#13585A"


def get_logo_path() -> Path | None:
    return LOGO_PATH if LOGO_PATH.is_file() else None


def get_mark_path() -> Path | None:
    return MARK_PATH if MARK_PATH.is_file() else None


def get_favicon_path() -> Path | None:
    return FAVICON_PATH if FAVICON_PATH.is_file() else None


def get_page_icon() -> str:
    """Return transparent favicon PNG path string when available, else neutral placeholder."""
    fav = get_favicon_path()
    return str(fav) if fav is not None else "DM"


@lru_cache(maxsize=4)
def _image_to_data_uri(path_str: str) -> str:
    raw = Path(path_str).read_bytes()
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def render_brand_logo_html(
    *,
    max_width_px: int = 210,
    alt_text: str = "DairyMitra Smart Dairy Management",
    subtitle: str | None = None,
    compact: bool = False,
) -> str:
    """Render responsive light-backed logo card preserving aspect ratio and contrast.

    Transparent navy/green wordmark requires a light surface (#FFFFFF) for strong contrast.
    If the logo asset is missing, renders a clean typographic placeholder (never milk-glass icon).
    """
    from html import escape

    logo = get_logo_path()
    pad = "0.55rem 0.7rem" if compact else "0.8rem 1.0rem"
    sub_html = (
        f'<div class="dm-brand-sub">{escape(subtitle)}</div>'
        if subtitle
        else ""
    )
    if logo is not None:
        uri = _image_to_data_uri(str(logo))
        img_html = (
            f'<img src="{uri}" alt="{escape(alt_text)}" '
            f'style="display:block;width:100%;max-width:{int(max_width_px)}px;height:auto;'
            f'object-fit:contain;margin:0 auto;" />'
        )
    else:
        img_html = (
            f'<div style="font-weight:800;font-size:1.18rem;letter-spacing:-0.02em;color:{BRAND_NAVY};">'
            f'Dairy<span style="color:{BRAND_GREEN};">Mitra</span>'
            f'<span style="display:block;font-size:0.68rem;font-weight:500;color:#52606D;margin-top:0.15rem;">'
            f'Brand asset placeholder — add assets/branding/dairymitra-logo.png</span></div>'
        )
    return (
        f'<div class="dm-brand-card" style="padding:{pad};">'
        f"{img_html}"
        f"{sub_html}"
        f"</div>"
    )
