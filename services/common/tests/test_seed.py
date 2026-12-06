from pathlib import Path

import pytest
from pydantic import BaseModel

from northwind_common.seed import SeedError, load_seed


class InstrumentSeed(BaseModel):
    symbol: str
    price: float


class ExchangeSeed(BaseModel):
    instruments: list[InstrumentSeed]


def test_loads_valid_seed(tmp_path: Path) -> None:
    (tmp_path / "exchange.json").write_text('{"instruments": [{"symbol": "AAPX", "price": 101.5}]}')

    seed = load_seed(tmp_path, "exchange", ExchangeSeed)

    assert seed == ExchangeSeed(instruments=[InstrumentSeed(symbol="AAPX", price=101.5)])


def test_missing_seed_names_the_expected_path(tmp_path: Path) -> None:
    with pytest.raises(SeedError, match=r"exchange\.json is missing"):
        load_seed(tmp_path, "exchange", ExchangeSeed)


def test_malformed_json_is_reported_as_invalid(tmp_path: Path) -> None:
    (tmp_path / "exchange.json").write_text("{not json")

    with pytest.raises(SeedError, match=r"exchange\.json is invalid"):
        load_seed(tmp_path, "exchange", ExchangeSeed)


def test_schema_mismatch_names_the_bad_field(tmp_path: Path) -> None:
    (tmp_path / "exchange.json").write_text('{"instruments": [{"symbol": "AAPX"}]}')

    with pytest.raises(SeedError, match=r"instruments\.0\.price"):
        load_seed(tmp_path, "exchange", ExchangeSeed)
