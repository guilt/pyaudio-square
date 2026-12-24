import re

import pytest

from tests.support import ALL_CARD_PANS, NETWORK_RULES, TRACKS, luhn_valid


@pytest.mark.parametrize("key,pan", ALL_CARD_PANS)
def test_fake_pan_meets_luhn_and_network_rules(key, pan):
    _, pattern, lengths = NETWORK_RULES[key]
    assert pan.isdigit()
    assert len(pan) in lengths
    assert re.match(pattern, pan) is not None
    assert luhn_valid(pan)


@pytest.mark.parametrize("filename,track_number,payload", TRACKS)
def test_fixture_track_format_length_and_service_code(filename, track_number, payload):
    assert len(payload) + 3 <= (79 if track_number == 1 else (40 if track_number == 2 else 107))
    if track_number == 3:
        return
    if track_number == 1:
        parts = payload.split("^")
        assert len(parts) == 3
        assert parts[0].startswith("B")
        pan = parts[0][1:]
        tail = parts[2]
    else:
        pan, tail = payload.split("=", 1)
    expiry, service = tail[:4], tail[4:7]
    assert 1 <= int(expiry[2:4]) <= 12
    assert service in ("101", "121")
    key = filename.split("_")[1]
    _, pattern, lengths = NETWORK_RULES[key]
    assert len(pan) in lengths
    assert re.match(pattern, pan) is not None
    assert luhn_valid(pan)
