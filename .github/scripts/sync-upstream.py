"""Mirror xSROMap's static site while retaining this mirror's attribution."""

import filecmp
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def sync(upstream: Path, site: Path) -> None:
    upstream = upstream.resolve()
    site = site.resolve()
    if upstream == site or upstream.is_relative_to(site) or site.is_relative_to(upstream):
        raise ValueError("Upstream and site must be separate directories")

    # Validate the expected layout before modifying any files.
    for name in ("index.html", "LICENSE", "assets"):
        if not (upstream / name).exists():
            raise ValueError(f"Upstream is missing {name}")
    html = (upstream / "index.html").read_text(encoding="utf-8")
    start_marker = '\t\t\t\t<div class="sidebar-header">'
    end_marker = "\t\t\t\t<!-- sidebar-menu  -->"
    if start_marker not in html or end_marker not in html or "</head>" not in html:
        raise ValueError("Upstream sidebar changed; review attribution placement")
    attribution = (site / ".github/mirror-attribution.html").read_text(encoding="utf-8")
    start = html.index(start_marker)
    end = html.index(end_marker, start)
    html = html[:start] + attribution + html[end:]
    html = html.replace('</head>', '\t<link rel="stylesheet" href="mirror.css">\n</head>', 1)
    html = html.replace('<span>Support me!</span>', '<span>Support JellyBitz</span>', 1)
    commit = subprocess.check_output(
        ["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True
    ).strip()

    source_assets = upstream / "assets"
    target_assets = site / "assets"
    source_files = {p.relative_to(source_assets): p for p in source_assets.rglob("*") if p.is_file()}
    if any(p.is_symlink() for p in upstream.rglob("*")):
        raise ValueError("Upstream must not contain symbolic links")
    if any(p.is_symlink() for p in target_assets.rglob("*")):
        raise ValueError("Site assets must not contain symbolic links")
    avatar = Path("img/pfp.gif")
    for relative, source in source_files.items():
        if relative == avatar:
            continue
        target = target_assets / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or not filecmp.cmp(source, target, shallow=False):
            shutil.copyfile(source, target)
    for target in target_assets.rglob("*"):
        relative = target.relative_to(target_assets)
        if target.is_file() and relative != avatar and relative not in source_files:
            target.unlink()
    for directory in sorted(target_assets.rglob("*"), reverse=True):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()

    (site / "index.html").write_text(html, encoding="utf-8", newline="\n")
    shutil.copyfile(upstream / "LICENSE", site / "LICENSE")
    (site / ".nojekyll").touch()
    # A meaningful weekly check record also prevents schedule inactivity expiry.
    record = {
        "repository": "JellyBitz/xSROMap",
        "branch": "master",
        "commit": commit,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (site / ".github/upstream-sync.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Synced JellyBitz/xSROMap at {commit}")


if __name__ == "__main__":
    sync(Path(sys.argv[1]), Path(sys.argv[2]))
