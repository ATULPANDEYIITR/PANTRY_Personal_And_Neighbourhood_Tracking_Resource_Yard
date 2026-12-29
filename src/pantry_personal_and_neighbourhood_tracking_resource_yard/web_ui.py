"""Allow-listed static browser assets for the PANTRY workspace."""
from __future__ import annotations

import os
from pathlib import Path


_ASSETS: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app": ("index.html", "text/html; charset=utf-8"),
    "/app/": ("index.html", "text/html; charset=utf-8"),
    "/assets/app.css": ("assets/app.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("assets/app.js", "text/javascript; charset=utf-8"),
    "/assets/icon.svg": ("assets/icon.svg", "image/svg+xml"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
}


def load_web_asset(path: str) -> tuple[bytes, str] | None:
    """Load a known static asset without exposing arbitrary filesystem paths."""
    asset = _ASSETS.get(path)
    if asset is None:
        return None

    relative_path, content_type = asset
    configured_root = os.environ.get("PANTRY_WEB_ROOT")
    roots = [Path(configured_root).expanduser()] if configured_root else []
    roots.extend((Path.cwd() / "web", Path(__file__).resolve().parents[2] / "web"))

    for root in roots:
        try:
            candidate = (root.resolve() / relative_path).resolve()
            candidate.relative_to(root.resolve())
            if candidate.is_file():
                return candidate.read_bytes(), content_type
        except (OSError, ValueError):
            continue
    return None
