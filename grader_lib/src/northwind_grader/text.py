import re
from decimal import Decimal

GROUPED = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?"
PLAIN = r"\d+(?:\.\d+)?"
NUMBER_PATTERN = re.compile(rf"(?<![\w.])-?(?:{GROUPED}|{PLAIN})(?!\d|,\d{{3}}(?!\d))")


def numbers_in(text: str) -> list[Decimal]:
    return [Decimal(match.group().replace(",", "")) for match in NUMBER_PATTERN.finditer(text)]


def mentions_number(text: str, expected: Decimal, tolerance: Decimal) -> bool:
    return any(abs(number - expected) <= tolerance for number in numbers_in(text))


def mentions_symbol(text: str, symbol: str) -> bool:
    pattern = rf"(?<![A-Za-z0-9]){re.escape(symbol)}(?![A-Za-z0-9])"
    return re.search(pattern, text, re.IGNORECASE) is not None
