from collections.abc import Iterator
from pathlib import Path

import pytest

from northwind_exchange.testing import serve_exchange


@pytest.fixture
def exchange_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    with serve_exchange(tmp_path, "cli-test-token") as url:
        monkeypatch.setenv("NW_EXCHANGE_URL", url)
        yield url
