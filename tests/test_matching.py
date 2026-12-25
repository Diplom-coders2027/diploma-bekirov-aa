from datetime import date
from types import SimpleNamespace

import pytest

from matching import (
    calculate_mmr_score,
    calculate_roles_score,
    calculate_schedule_score,
    calculate_voice_score,
    calculate_compatibility,
    normalize_roles,
)


def make_player(**kwargs):
    defaults = {
        "mmr": 4000,
        "roles": "Керри, Мид",
        "playtime_start": None,
        "playtime_end": None,
        "timezone": None,
        "has_mic": True,
        "voice_platform": "discord",
    }

    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_mmr_same_value():
    assert calculate_mmr_score(4000, 4000) == 1.0


def test_mmr_difference():
    assert calculate_mmr_score(4000, 5000) == pytest.approx(0.6)


def test_mmr_invalid_values():
    assert calculate_mmr_score(None, 4000) is None
    assert calculate_mmr_score(-100, 4000) is None


def test_roles_normalization():
    roles = normalize_roles("Керри, Мид, Позиция 4")

    assert roles == {"carry", "mid", "support 4"}


def test_roles_matching():
    score = calculate_roles_score(
        "Керри, Мид",
        "Carry; Mid"
    )

    assert score == 1.0


def test_roles_partial_matching():
    score = calculate_roles_score(
        "Керри, Мид",
        "Керри, Саппорт"
    )

    assert score == pytest.approx(1 / 3)


def test_schedule_same_time_different_timezones():
    first = make_player(
        playtime_start="20:00",
        playtime_end="23:00",
        timezone="UTC"
    )

    second = make_player(
        playtime_start="22:00",
        playtime_end="01:00",
        timezone="Europe/Vilnius"
    )

    score = calculate_schedule_score(
        first,
        second,
        reference_date=date(2026, 1, 5)
    )

    assert score == 1.0


def test_schedule_crosses_midnight():
    first = make_player(
        playtime_start="22:00",
        playtime_end="02:00",
        timezone="UTC"
    )

    second = make_player(
        playtime_start="00:00",
        playtime_end="04:00",
        timezone="Europe/Vilnius"
    )

    score = calculate_schedule_score(
        first,
        second,
        reference_date=date(2026, 1, 5)
    )

    assert score == 1.0


def test_schedule_partial_overlap():
    first = make_player(
        playtime_start="20:00",
        playtime_end="23:00",
        timezone="UTC"
    )

    second = make_player(
        playtime_start="23:00",
        playtime_end="02:00",
        timezone="Europe/Vilnius"
    )

    score = calculate_schedule_score(
        first,
        second,
        reference_date=date(2026, 1, 5)
    )

    assert score == pytest.approx(2 / 3)


def test_schedule_missing_timezone():
    first = make_player(
        playtime_start="20:00",
        playtime_end="23:00",
        timezone=None
    )

    second = make_player(
        playtime_start="20:00",
        playtime_end="23:00",
        timezone="UTC"
    )

    assert calculate_schedule_score(first, second) is None


def test_voice_matching():
    first = make_player()
    second = make_player()

    assert calculate_voice_score(first, second) == 1.0


def test_voice_different_platforms():
    first = make_player(voice_platform="discord")
    second = make_player(voice_platform="steam")

    assert calculate_voice_score(first, second) == 0.5


def test_full_compatibility():
    first = make_player(
        mmr=4000,
        roles="Керри, Мид",
        playtime_start="20:00",
        playtime_end="23:00",
        timezone="UTC"
    )

    second = make_player(
        mmr=4500,
        roles="Carry, Mid",
        playtime_start="20:00",
        playtime_end="23:00",
        timezone="UTC"
    )

    result = calculate_compatibility(
        first,
        second,
        reference_date=date(2026, 1, 5)
    )

    assert result["score"] == 93
    assert result["available_weight"] == 100
    assert "mmr" in result["breakdown"]
    assert "roles" in result["breakdown"]
    assert "schedule" in result["breakdown"]
    assert "voice" in result["breakdown"]


def test_missing_data_recalculates_weights():
    first = make_player(
        mmr=4000,
        roles="",
        has_mic=None,
        playtime_start=None,
        playtime_end=None,
        timezone=None,
        voice_platform=None
    )

    second = make_player(
        mmr=4000,
        roles="",
        has_mic=None,
        playtime_start=None,
        playtime_end=None,
        timezone=None,
        voice_platform=None
    )

    result = calculate_compatibility(first, second)

    assert result["score"] == 100
    assert result["available_weight"] == 35
    assert list(result["breakdown"]) == ["mmr"]