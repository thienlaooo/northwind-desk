from pathlib import Path
from urllib.error import HTTPError

import pytest
from northwind_grader.admin_client import AdminClient, ExchangeAdmin, load_admin_token

from northwind_exchange.testing import serve_exchange

TOKEN = "grader-test-token"


def test_load_admin_token_strips_whitespace(tmp_path: Path) -> None:
    (tmp_path / "admin_token").write_text(f"{TOKEN}\n")

    assert load_admin_token(tmp_path / "admin_token") == TOKEN


def test_exchange_admin_reads_state_events_and_consistency(tmp_path: Path) -> None:
    with serve_exchange(tmp_path, TOKEN) as url:
        exchange = ExchangeAdmin(AdminClient(url, TOKEN))

        assert exchange.state()["total_value"] == 70000.0
        assert exchange.consistency() == {"consistent": True, "mismatches": []}
        assert exchange.events() == []


def test_wrong_token_is_rejected(tmp_path: Path) -> None:
    with serve_exchange(tmp_path, TOKEN) as url:
        with pytest.raises(HTTPError, match="401"):
            ExchangeAdmin(AdminClient(url, "wrong")).state()
