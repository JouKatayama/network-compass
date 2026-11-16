"""A file-based SQLite database must survive parallel requests (dev and demo use it)."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import create_database_engine


def test_an_in_memory_database_keeps_one_shared_connection() -> None:
    engine = create_database_engine("sqlite+pysqlite:///:memory:")
    assert isinstance(engine.pool, StaticPool)
    engine.dispose()


def test_a_file_database_gets_a_real_pool(tmp_path: Path) -> None:
    engine = create_database_engine(f"sqlite+pysqlite:///{tmp_path / 'a.db'}")
    assert not isinstance(engine.pool, StaticPool)
    engine.dispose()


def test_parallel_readers_and_writers_do_not_collide(tmp_path: Path) -> None:
    engine = create_database_engine(f"sqlite+pysqlite:///{tmp_path / 'b.db'}")
    with engine.begin() as connection:
        connection.execute(text("create table t (id integer primary key, n integer)"))

    def work(worker: int) -> int:
        done = 0
        for step in range(40):
            with engine.begin() as connection:
                if step % 4 == 0:
                    connection.execute(
                        text("insert into t (n) values (:n)"), {"n": worker * 1000 + step}
                    )
                else:
                    connection.execute(text("select count(*) from t")).scalar_one()
            done += 1
        return done

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(work, range(8)))
    assert results == [40] * 8
    with engine.connect() as connection:
        assert connection.execute(text("select count(*) from t")).scalar_one() == 8 * 10
    engine.dispose()
