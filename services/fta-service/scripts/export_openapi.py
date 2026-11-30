"""Write the OpenAPI contract to openapi.json (fta-web generates its types from it).

Usage:
    uv run python scripts/export_openapi.py [output-path]
"""

import json
import sys
from pathlib import Path

from app.core.config import Settings
from app.main import create_app

DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "openapi.json"


def main() -> None:
    """Build the app with local defaults and write its OpenAPI document."""
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUTPUT
    app = create_app(Settings(LOG_LEVEL="WARNING"))
    spec = app.openapi()
    output.write_text(
        json.dumps(spec, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
