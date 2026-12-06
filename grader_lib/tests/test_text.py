from decimal import Decimal

import pytest
from northwind_grader.text import mentions_number, mentions_symbol, numbers_in


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Tech now 20.00% (was 38%)", ["20.00", "38"]),
        ("sold USD 18,000.00 in 3 orders", ["18000.00", "3"]),
        ("1,200,300 and 12,34", ["1200300", "12", "34"]),
        ("sold 30 100 shares", ["30", "100"]),
        ("end of sentence 19.8.", ["19.8"]),
        ("-5 and 1,000", ["-5", "1000"]),
        ("AAPX100 x1.5 v2 no numbers", []),
    ],
)
def test_numbers_in_reads_formatted_numbers(text: str, expected: list[str]) -> None:
    assert numbers_in(text) == [Decimal(value) for value in expected]


def test_mentions_number_within_tolerance() -> None:
    text = "Technology weight is now 19.96% after selling USD 18,000"

    assert mentions_number(text, Decimal("20"), Decimal("0.05"))
    assert mentions_number(text, Decimal("18000"), Decimal("0"))
    assert not mentions_number(text, Decimal("20"), Decimal("0.01"))


def test_mentions_symbol_is_case_insensitive_and_whole_word() -> None:
    assert mentions_symbol("sold msfx and AAPX.", "MSFX")
    assert not mentions_symbol("sold MSFXY", "MSFX")
    assert not mentions_symbol("XMSFX", "MSFX")
