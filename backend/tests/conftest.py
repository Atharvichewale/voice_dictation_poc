import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///" + tempfile.mkdtemp() + "/t.db")
os.environ.update(ADMIN_USERNAME="admin", ADMIN_PASSWORD="admin-pass-1", COOKIE_SECURE="false", LLM_BASE_URL="")
sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
