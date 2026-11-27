"""The Accenture Japan sample people: who they are and how their photos are wired.

The mix is a product decision (2026-11-26): about 80% Japanese, 10% Chinese and 10% from India,
Korea and the West. Seven people have no photo and show their initials: five for whom no suitable
licensed photo has been found yet, and two (A039, A040) that exercise the fallback on purpose.
"""

from pathlib import Path

import pytest
from network_compass_synthetic.generator import (
    ACCENTURE_AVATAR_SLOTS_WITHOUT_PHOTO,
    ACCENTURE_PEOPLE_NAMES,
    generate_dataset,
)
from network_compass_synthetic.models import SyntheticDataset

CHINESE = {"Wang Ying", "Chen Mei", "Zhang Min", "Li Wei"}
OTHER = {"Arjun Sharma", "Michael Torres", "Sarah Johnson", "David Kim"}  # India, West, West, Korea
NO_PHOTO = {
    "Wang Ying", "Chen Mei", "Zhang Min", "Li Wei", "David Kim",  # photos still to be found
    "Endo Ryota", "Yanagida Akari",  # A039 has no network, A040 has no photo on purpose
}  # fmt: skip
AVATAR_DIR = Path(__file__).resolve().parents[3] / "apps" / "web" / "public" / "avatars"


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


def test_the_slots_without_a_photo_are_exactly_the_seven_people() -> None:
    assert {ACCENTURE_PEOPLE_NAMES[slot - 1] for slot in ACCENTURE_AVATAR_SLOTS_WITHOUT_PHOTO} == (
        NO_PHOTO
    )


def test_the_dataset_gives_each_photographed_person_their_own_local_file(
    accenture: SyntheticDataset,
) -> None:
    by_name = {p.display_name: p for p in accenture.people}
    assert set(by_name) == set(ACCENTURE_PEOPLE_NAMES)
    urls = []
    for slot, name in enumerate(ACCENTURE_PEOPLE_NAMES, start=1):
        url = by_name[name].avatar_url
        if name in NO_PHOTO:
            assert url is None
        else:
            assert url == f"/avatars/a{slot:03d}.jpg"
            urls.append(url)
    assert len(urls) == len(set(urls)) == 33  # nobody shares a face


def test_every_referenced_photo_is_a_small_jpeg_in_the_web_public_folder_and_nothing_else_is() -> (
    None
):
    expected = {
        f"a{slot:03d}.jpg"
        for slot in range(1, 41)
        if slot not in ACCENTURE_AVATAR_SLOTS_WITHOUT_PHOTO
    }
    assert {p.name for p in AVATAR_DIR.glob("*") if p.is_file()} == expected
    for name in expected:
        data = (AVATAR_DIR / name).read_bytes()
        assert data[:2] == b"\xff\xd8", f"{name} is not a JPEG"
        assert len(data) < 60_000, f"{name} is {len(data)} bytes; avatars are 256px thumbnails"
