from __future__ import annotations

import time

import pytest

from app.application.auth.errors import AuthError
from app.application.auth.init_data import validate_init_data
from tests.auth_utils import TEST_BOT_TOKEN, build_init_data


def _validate(raw: str, *, ttl: int = 300) -> object:
    return validate_init_data(
        raw,
        bot_token=TEST_BOT_TOKEN,
        ttl_seconds=ttl,
    )


def test_valid_init_data() -> None:
    raw = build_init_data(telegram_id=777001, start_param="b_miza__book")
    result = _validate(raw)
    assert result.user.id == 777001
    assert result.start_param == "b_miza__book"
    assert result.business_slug_from_start_param() == "miza"
    assert len(result.fingerprint) == 64


def test_wrong_bot_token_is_rejected() -> None:
    raw = build_init_data(bot_token="999:WRONG")
    with pytest.raises(AuthError) as error:
        _validate(raw)
    assert error.value.code == "INIT_DATA_INVALID"


def test_tampered_user_is_rejected() -> None:
    raw = build_init_data(telegram_id=777002)
    # Replace the user payload while keeping the old hash.
    tampered = raw.replace("%22id%22%3A777002", "%22id%22%3A777003")
    assert tampered != raw
    with pytest.raises(AuthError) as error:
        _validate(tampered)
    assert error.value.code == "INIT_DATA_INVALID"


def test_missing_hash_is_rejected() -> None:
    raw = build_init_data(omit_hash=True)
    with pytest.raises(AuthError) as error:
        _validate(raw)
    assert error.value.code == "INIT_DATA_INVALID"


def test_empty_init_data_is_rejected() -> None:
    with pytest.raises(AuthError) as error:
        _validate("")
    assert error.value.code == "INIT_DATA_INVALID"


def test_invalid_user_json_is_rejected() -> None:
    raw = build_init_data(raw_user="not-json")
    with pytest.raises(AuthError) as error:
        _validate(raw)
    assert error.value.code == "INIT_DATA_INVALID"


def test_expired_auth_date_is_rejected() -> None:
    raw = build_init_data(auth_date=int(time.time()) - 1000)
    with pytest.raises(AuthError) as error:
        _validate(raw)
    assert error.value.code == "INIT_DATA_EXPIRED"


def test_future_auth_date_is_rejected() -> None:
    raw = build_init_data(auth_date=int(time.time()) + 3600)
    with pytest.raises(AuthError) as error:
        _validate(raw)
    assert error.value.code == "INIT_DATA_INVALID"


def test_missing_bot_token_fails_closed() -> None:
    raw = build_init_data()
    with pytest.raises(AuthError) as error:
        validate_init_data(raw, bot_token="", ttl_seconds=300)
    assert error.value.code == "AUTH_UNAVAILABLE"


def test_invalid_start_param_is_rejected() -> None:
    raw = build_init_data(start_param="bad param!")
    with pytest.raises(AuthError) as error:
        _validate(raw)
    assert error.value.code == "INIT_DATA_INVALID"
