from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from northwind_common.settings import ServiceSettings

VALID_HASH = "a" * 64


def test_reads_prefixed_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NW_START_TIME", "2026-03-02T09:30:00+00:00")
    monkeypatch.setenv("NW_ADMIN_TOKEN_HASH", VALID_HASH)
    monkeypatch.setenv("NW_SEED_DIR", "/tmp/seed")

    settings = ServiceSettings()

    assert settings.start_time == datetime(2026, 3, 2, 9, 30, tzinfo=UTC)
    assert settings.admin_token_hash == VALID_HASH
    assert settings.seed_dir == Path("/tmp/seed")


def test_rejects_start_time_without_timezone() -> None:
    with pytest.raises(ValidationError, match="timezone"):
        ServiceSettings(start_time=datetime(2026, 3, 2, 9, 30), admin_token_hash=VALID_HASH)


def test_rejects_admin_hash_that_is_not_sha256_hex() -> None:
    with pytest.raises(ValidationError, match="admin_token_hash"):
        ServiceSettings(start_time=datetime(2026, 3, 2, tzinfo=UTC), admin_token_hash="plain")


def test_fails_when_required_variables_are_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NW_START_TIME", raising=False)
    monkeypatch.delenv("NW_ADMIN_TOKEN_HASH", raising=False)
    with pytest.raises(ValidationError, match="start_time"):
        ServiceSettings()
