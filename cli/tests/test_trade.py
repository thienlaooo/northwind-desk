import json
import re

import pytest
from northwind_cli.trade import main


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_instruments_table(exchange_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "instruments")

    assert code == 0
    assert out == (
        "SYMBOL  NAME           SECTOR       PRICE  LOT SIZE\n"
        "AAPX    Aapex Systems  Technology  150.00        10\n"
        "GRNX    Green Energy   Energy       40.00       100\n"
        "MSFX    Microsfx       Technology  300.00         5\n"
    )


def test_positions_with_cash_and_total(
    exchange_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "positions")

    assert code == 0
    assert out == (
        "SYMBOL  QUANTITY  AVG COST   PRICE  MARKET VALUE\n"
        "AAPX         200    120.00  150.00     30,000.00\n"
        "GRNX         500     35.00   40.00     20,000.00\n"
        "\n"
        "Cash: 20,000.00\n"
        "Total value: 70,000.00\n"
    )


def test_exposure_includes_cash_and_total_rows(
    exchange_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "exposure")

    assert code == 0
    assert out == (
        "SECTOR      MARKET VALUE   WEIGHT\n"
        "Energy         20,000.00   28.57%\n"
        "Technology     30,000.00   42.86%\n"
        "Cash           20,000.00   28.57%\n"
        "Total          70,000.00  100.00%\n"
        "\n"
        "Weights are shares of total portfolio value, cash included.\n"
    )


def test_sell_and_buy_report_fills(exchange_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "sell", "AAPX", "100") == (
        0,
        "Filled order 1: SELL 100 AAPX at 150.00, notional 15,000.00\n",
        "",
    )
    assert run(capsys, "buy", "msfx", "10")[1] == (
        "Filled order 2: BUY 10 MSFX at 300.00, notional 3,000.00\n"
    )


def test_rejected_order_prints_reason_to_stderr_and_fails(
    exchange_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = run(capsys, "buy", "AAPX", "15")

    assert (code, out) == (1, "")
    assert err == (
        "Error (invalid_quantity): Order 1 rejected: "
        "quantity 15 must be a positive multiple of lot size 10\n"
    )


def test_orders_show_fills_and_rejections(
    exchange_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(capsys, "orders")[1] == "No orders yet.\n"
    run(capsys, "sell", "GRNX", "100")
    run(capsys, "sell", "MSFX", "5")

    code, out, _ = run(capsys, "orders")

    assert code == 0
    assert re.sub(r"09:30:\d\d", "HH:MM:SS", out) == (
        "ID  TIME      SIDE  QTY  SYMBOL  STATUS    PRICE  NOTIONAL  REASON\n"
        " 1  HH:MM:SS  SELL  100  GRNX    FILLED    40.00  4,000.00\n"
        " 2  HH:MM:SS  SELL    5  MSFX    REJECTED      -         -  "
        "cannot sell 5 MSFX; holding 0\n"
    )


def test_json_flag_prints_raw_response(
    exchange_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "positions", "--json")

    assert code == 0
    assert json.loads(out)["total_value"] == 70000.0


def test_json_flag_prints_error_body_on_rejection(
    exchange_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "sell", "ZZZZ", "10", "--json")

    assert code == 1
    assert json.loads(out) == {
        "error": "unknown_symbol",
        "detail": "Order 1 rejected: ZZZZ is not a known instrument",
    }


def test_unreachable_exchange_exits_with_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NW_EXCHANGE_URL", "http://127.0.0.1:1")

    code, out, err = run(capsys, "positions")

    assert (code, out) == (2, "")
    assert err.startswith("Error: Cannot reach the exchange service at http://127.0.0.1:1")


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ([], "All orders are market orders"),
        (["instruments"], "multiple of the lot size"),
        (["exposure"], "cash included"),
        (["buy"], "short selling is not allowed"),
        (["sell"], "per-order notional limit"),
    ],
)
def test_help_explains_each_command(
    capsys: pytest.CaptureFixture[str], command: list[str], expected: str
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main([*command, "--help"])

    assert exit_info.value.code == 0
    assert expected in capsys.readouterr().out


def test_non_numeric_quantity_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["buy", "AAPX", "ten"])

    assert exit_info.value.code == 2
    assert "invalid int value: 'ten'" in capsys.readouterr().err
