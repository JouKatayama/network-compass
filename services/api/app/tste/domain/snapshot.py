import hashlib
import json
from datetime import date

from app.tste.domain.dataset import TsteDataset
from app.tste.domain.scenario import RULES_VERSION, SEARCH_VERSION, SearchConfig


def snapshot_hash(dataset: TsteDataset, as_of: date, config: SearchConfig) -> str:
    """Stable fingerprint of everything that determines a run's result.

    The wall-clock limit is excluded: it only decides whether a run is cut short, which is
    reported separately as a timeout.
    """
    payload = {
        "dataset": dataset.model_dump(mode="json"),
        "as_of": as_of.isoformat(),
        "config": config.model_dump(mode="json", exclude={"time_limit_seconds"}),
        "rules_version": RULES_VERSION,
        "search_version": SEARCH_VERSION,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
