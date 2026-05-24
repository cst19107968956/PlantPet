from pathlib import Path
import sys


QUALITY_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = QUALITY_ROOT.parent
CODE_ROOT = next(WORKSPACE_ROOT.glob("02-*"))
WEB_ROOT = CODE_ROOT / "src" / "web"

if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))
