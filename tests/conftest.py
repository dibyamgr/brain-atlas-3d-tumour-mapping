"""Make the project folder importable (brain_atlas, web, scripts) when running pytest."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def lobe_script():
    """Load scripts/build_lobe_atlas.py as a module (it is a script, not a package)."""
    spec = importlib.util.spec_from_file_location("build_lobe_atlas", ROOT / "scripts" / "build_lobe_atlas.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
