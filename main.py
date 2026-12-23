"""Water Buddy v2.0 (Dripsy) — Root Application Launcher & CLI Utilities."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Ensure the project root is in sys.path for clean package imports
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from water_buddy import __version__


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Water Buddy — animated desktop hydration companion")
    parser.add_argument("--version", action="version", version=f"Water Buddy v{__version__}")
    parser.add_argument(
        "--ui",
        choices=("auto", "qt", "tk"),
        default=None,
        help="UI backend to launch (default: auto, prefers PySide6 Qt)",
    )
    parser.add_argument(
        "--reset-position",
        action="store_true",
        help="Reset the mascot overlay position to bottom-right corner",
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="Print system diagnostics JSON and exit",
    )
    parser.add_argument(
        "--export-assets",
        metavar="DIR",
        default=None,
        help="Export Dripsy 2.0 animated GIFs and showcase sheet to DIR and exit",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.diagnostics:
        from water_buddy.services.diagnostics import Diagnostics
        from water_buddy.services.paths import AppPaths

        diag = Diagnostics(AppPaths.default())
        print(json.dumps(diag.system_summary(), indent=2))
        diag.close()
        return 0

    if args.export_assets:
        from water_buddy.graphics import character
        from water_buddy.services import config as cfgmod

        cfg = cfgmod.load_config()
        out_dir = Path(args.export_assets)
        color = cfg.get("character_color", "#4CC3F7")
        accessory = cfg.get("character_accessory", "leaf")
        for st in character.ANIMATION_STATES:
            character.export_state_gif(st, out_dir / st / f"{st}.gif", color=color, accessory=accessory, size=200)
        character.export_character_sheet(out_dir / "dripsy_showcase.png", color=color, accessory=accessory)
        print(f"Exported Dripsy 2.0 assets to {out_dir}")
        return 0

    from water_buddy.main import WaterBuddyApp

    app = WaterBuddyApp(ui_backend=args.ui, reset_position=args.reset_position)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
