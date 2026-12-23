import os
import sys
import tempfile
from pathlib import Path

# Configure the server before anything imports it: a throwaway database and secrets.
_tmp = Path(tempfile.mkdtemp(prefix="builderlens-test-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ["BUILDERLENS_SECRETS"] = str(_tmp / "secrets")
os.environ.pop("REDIS_URL", None)
sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))

import pytest  # noqa: E402

from make_demo import build  # noqa: E402


@pytest.fixture(scope="session")
def demo_home(tmp_path_factory):
    return build(tmp_path_factory.mktemp("demo") / "home")
