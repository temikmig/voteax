import argparse
import json
from pathlib import Path

from app.main import create_app

parser = argparse.ArgumentParser(description="Сохранить или сверить OpenAPI.")
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
target = Path(__file__).resolve().parents[2] / "contracts" / "openapi.json"
schema = (
    json.dumps(create_app().openapi(), ensure_ascii=False, indent=2, sort_keys=True)
    + "\n"
)
if args.check:
    if not target.is_file() or target.read_text(encoding="utf-8") != schema:
        parser.exit(
            1,
            "Обновите OpenAPI: uv run --locked --project apps/api "
            "python apps/api/export_openapi.py\n",
        )
else:
    target.parent.mkdir(exist_ok=True)
    target.write_text(schema, encoding="utf-8")
