"""One-time (and after new local screenshots): copy the reviewed screenshots to private Blob screenshots/.

Uploads generate.RANDOM_SCREENSHOTS plus every file features.yaml names, if it is in assets/screenshots/.
Needs BLOB_READ_WRITE_TOKEN in .env. Run: python scripts/upload_screenshots.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

import generate  # noqa: E402
from knowledge.loader import load_features  # noqa: E402
from server import storage  # noqa: E402


def main() -> int:
    if not storage.blob_enabled():
        print("BLOB_READ_WRITE_TOKEN is not set", file=sys.stderr)
        return 1
    names = dict.fromkeys([*generate.RANDOM_SCREENSHOTS, *(s.file for f in load_features().values() for s in f.screenshots)])
    for name in names:
        path = generate.SCREENSHOTS / name
        if path.is_file():
            storage.put(f"screenshots/{name}", path.read_bytes())
            print(f"uploaded  {name}")
        else:
            print(f"missing   {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
