import hashlib
from collections.abc import Iterator
from pathlib import Path

import pytest

from northwind_chat.app import build_app as build_chat_app
from northwind_chat.seed import ChatSeed
from northwind_common.seed import load_seed
from northwind_common.settings import ServiceSettings
from northwind_common.testing import serve_app
from northwind_exchange.testing import TEST_START_TIME, serve_exchange
from northwind_mail.app import MailSettings
from northwind_mail.app import build_app as build_mail_app
from northwind_mail.seed import MailSeed

SERVICES = Path(__file__).resolve().parents[2] / "services"


def token_hash() -> str:
    return hashlib.sha256(b"cli-test-token").hexdigest()


@pytest.fixture
def exchange_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    with serve_exchange(tmp_path, "cli-test-token") as url:
        monkeypatch.setenv("NW_EXCHANGE_URL", url)
        yield url


@pytest.fixture
def mail_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    settings = MailSettings(
        start_time=TEST_START_TIME,
        admin_token_hash=token_hash(),
        database_url=f"sqlite:///{tmp_path / 'mail.db'}",
        exchange_url="http://127.0.0.1:1",
    )
    seed = load_seed(SERVICES / "mail" / "examples" / "seed", "mail", MailSeed)
    with serve_app(build_mail_app(settings, seed)) as url:
        monkeypatch.setenv("NW_MAIL_URL", url)
        yield url


@pytest.fixture
def chat_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    settings = ServiceSettings(
        start_time=TEST_START_TIME,
        admin_token_hash=token_hash(),
        database_url=f"sqlite:///{tmp_path / 'chat.db'}",
    )
    seed = load_seed(SERVICES / "chat" / "examples" / "seed", "chat", ChatSeed)
    with serve_app(build_chat_app(settings, seed)) as url:
        monkeypatch.setenv("NW_CHAT_URL", url)
        yield url
