"""ローカル開発用 DB テーブル作成スクリプト。dev.ps1 から呼ばれる。"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
API_DIR = os.path.join(REPO_ROOT, "services", "api")
SYNTHETIC_DIR = os.path.join(REPO_ROOT, "tools", "synthetic-data")

sys.path.insert(0, API_DIR)
sys.path.insert(0, SYNTHETIC_DIR)

os.chdir(API_DIR)

db_url = os.environ.get("DATABASE_URL", "sqlite+pysqlite:///network_compass_dev.db")
os.environ["DATABASE_URL"] = db_url

from app.infrastructure.database import Base, create_database_engine  # noqa: E402

engine = create_database_engine(db_url)
Base.metadata.create_all(engine)
print(f"Tables ready: {db_url}")
