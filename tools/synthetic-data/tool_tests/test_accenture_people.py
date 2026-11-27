"""The Accenture Japan sample people: who they are and how their photos are wired.

The mix is a product decision (2026-11-26): about 80% Japanese, 10% Chinese and 10% from India,
Korea and the West. Two people deliberately have no photo, to exercise the fallback.
"""

import pytest
from network_compass_synthetic.generator import (
    ACCENTURE_AVATAR_PHOTO_IDS,
    ACCENTURE_PEOPLE_NAMES,
    generate_dataset,
)
from network_compass_synthetic.models import SyntheticDataset

CHINESE = {"Wang Ying", "Chen Mei", "Zhang Min", "Li Wei"}
OTHER = {"Arjun Sharma", "Michael Torres", "Sarah Johnson", "David Kim"}  # India, West, West, Korea
NO_PHOTO = {"Endo Ryota", "Yanagida Akari"}  # A039 has no network, A040 has no photo


@pytest.fixture(scope="module")
def accenture() -> SyntheticDataset:
    return generate_dataset("accenture")


def test_forty_people_and_the_mix_is_eighty_ten_ten() -> None:
    names = set(ACCENTURE_PEOPLE_NAMES)
    assert len(ACCENTURE_PEOPLE_NAMES) == 40
    assert len(names) == 40
    assert CHINESE.issubset(names)
    assert OTHER.issubset(names)
    assert len(CHINESE) == 4 and len(OTHER) == 4 and not CHINESE & OTHER
    japanese = [n for n in ACCENTURE_PEOPLE_NAMES if n not in CHINESE | OTHER]
    assert len(japanese) == 32  # 80%


def test_every_photo_id_is_a_distinct_number_and_only_the_two_edge_cases_have_none() -> None:
    assert len(ACCENTURE_AVATAR_PHOTO_IDS) == 40
    real = [i for i in ACCENTURE_AVATAR_PHOTO_IDS if i is not None]
    assert all(isinstance(i, int) and i > 0 for i in real)
    assert len(real) == len(set(real))  # nobody shares a face
    assert len(real) == 38
    pairs = zip(ACCENTURE_PEOPLE_NAMES, ACCENTURE_AVATAR_PHOTO_IDS, strict=True)
    assert [name for name, photo_id in pairs if photo_id is None] == sorted(NO_PHOTO)


def test_the_dataset_gives_each_person_their_own_photo_and_the_edge_cases_none(
    accenture: SyntheticDataset,
) -> None:
    by_name = {p.display_name: p for p in accenture.people}
    assert set(by_name) == set(ACCENTURE_PEOPLE_NAMES)
    for name, photo_id in zip(ACCENTURE_PEOPLE_NAMES, ACCENTURE_AVATAR_PHOTO_IDS, strict=True):
        url = by_name[name].avatar_url
        if name in NO_PHOTO:
            assert url is None
        else:
            assert url is not None and f"/photos/{photo_id}/pexels-photo-{photo_id}.jpeg" in url
            assert url.startswith("https://images.pexels.com/photos/")
