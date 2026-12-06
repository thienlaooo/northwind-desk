import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from northwind_common.seed import load_seed
from northwind_common.settings import ServiceSettings
from northwind_common.testing import serve_app
from northwind_exchange.app import build_app
from northwind_exchange.seed import ExchangeSeed

EXAMPLE_SEED_DIR = Path(__file__).resolve().parents[2] / "examples" / "seed"
TEST_START_TIME = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@contextmanager
def serve_exchange(
    state_dir: Path, admin_token: str, peer_token: str | None = None
) -> Iterator[str]:
    settings = ServiceSettings(
        start_time=TEST_START_TIME,
        admin_token_hash=token_hash(admin_token),
        peer_token_hash=None
        if peer_token is None
        else hashlib.sha256(peer_token.encode()).hexdigest(),
        database_url=f"sqlite:///{state_dir / 'exchange.db'}",
    )
    with serve_app(
        build_app(settings, load_seed(EXAMPLE_SEED_DIR, "exchange", ExchangeSeed))
    ) as url:
        yield url
