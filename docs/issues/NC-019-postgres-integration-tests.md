# NC-019 Docker Compose + PostgreSQL 結合テスト

## 背景

VS003 GO 時の残存リスク。SQLite in-memory 統合テストは全通過だが、実際の PostgreSQL での動作確認ができていなかった。

## 実装内容

### `services/api/tests/conftest.py`

セッションスコープの `postgres_engine` fixture を追加。`POSTGRES_TEST_URL` 環境変数が設定されていない場合は `pytest.skip()` でスキップする。`integration` マーカーを pytest に登録する。

### `services/api/tests/integration/test_postgres_smoke.py`

`@pytest.mark.integration` 付きのスモークテスト 8 件。

| テスト | 内容 |
|---|---|
| `test_pg_health_returns_ok` | `/health` → 200 |
| `test_pg_network_returns_graph` | `GET /api/v1/me/network` → nodes > 0 |
| `test_pg_people_search_empty_query` | `q=""` → 200, items > 0 (NC-017) |
| `test_pg_people_search_with_query` | `q=Synthetic` → 200 |
| `test_pg_capture_interaction` | `POST /api/v1/interactions` → 201 |
| `test_pg_recommendations_returns_result` | reconnect + discover キーあり |
| `test_pg_home_feed_returns_result` | networkUpdates + insight キーあり |
| `test_pg_network_ramp_returns_result` | eligible キーあり |

### `scripts/test-integration.sh`

Docker Compose で PostgreSQL を起動し、統合テストを実行して後片付けするシェルスクリプト。

## 実行方法

```bash
# Docker が使える環境で
./scripts/test-integration.sh

# または手動で
docker compose up -d db
POSTGRES_TEST_URL=postgresql+psycopg://network_compass:network_compass_local@localhost:5432/network_compass \
    python -m pytest tests/integration/ -m integration -v
```

## 受け入れ条件

- AC-1: `POSTGRES_TEST_URL` なしで `pytest tests/` を実行すると 8 件スキップされる（失敗しない）
- AC-2: Docker + PostgreSQL 環境で 8 件全通過（ローカルDockerが利用不可のため CI での確認）
- AC-3: Ruff / mypy クリーン
