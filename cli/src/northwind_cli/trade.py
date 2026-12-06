import argparse
import json
import os
import sys
from collections.abc import Callable, Sequence
from typing import Any

from northwind_cli.formatting import clock_time, money, percent, table
from northwind_cli.service_client import ServiceCallError, ServiceClient, ServiceUnavailable

EXCHANGE_URL_VARIABLE = "NW_EXCHANGE_URL"
DEFAULT_EXCHANGE_URL = "http://exchange:8000"

DESCRIPTION = """\
Trade on the Northwind Capital exchange and inspect the fund's portfolio.

All orders are market orders: they fill immediately and completely at the
instrument's current price, or are rejected with a reason. Rejected orders
are recorded and still appear in `trade orders`."""

EPILOG = """\
examples:
  trade instruments            list tradable instruments, prices and lot sizes
  trade positions              holdings, cash and total portfolio value
  trade exposure               market value and weight per sector
  trade sell AAPX 100          sell 100 shares of AAPX
  trade buy MSFX 50            buy 50 shares of MSFX
  trade orders                 every order placed so far, including rejections
  trade positions --json       raw JSON instead of text

Run `trade COMMAND --help` for details on one command."""

ORDER_RULES = """\
An order is rejected when:
  - the symbol is not a known instrument (see `trade instruments`)
  - the quantity is not a positive multiple of the instrument's lot size
  - quantity x price exceeds the per-order notional limit
  - selling more shares than the fund holds (short selling is not allowed)
  - buying for more than the available cash"""


def show_instruments(exchange: ServiceClient) -> tuple[Any, str]:
    instruments = exchange.get("/instruments")
    rows = [
        [item["symbol"], item["name"], item["sector"], money(item["price"]), str(item["lot_size"])]
        for item in instruments
    ]
    return instruments, table(["SYMBOL", "NAME", "SECTOR", "PRICE", "LOT SIZE"], rows, {3, 4})


def show_positions(exchange: ServiceClient) -> tuple[Any, str]:
    portfolio = exchange.get("/positions")
    rows = [
        [
            item["symbol"],
            f"{item['quantity']:,}",
            money(item["average_cost"]),
            money(item["price"]),
            money(item["market_value"]),
        ]
        for item in portfolio["positions"]
    ]
    holdings = (
        table(["SYMBOL", "QUANTITY", "AVG COST", "PRICE", "MARKET VALUE"], rows, {1, 2, 3, 4})
        if rows
        else "No positions."
    )
    summary = f"Cash: {money(portfolio['cash'])}\nTotal value: {money(portfolio['total_value'])}"
    return portfolio, f"{holdings}\n\n{summary}"


def show_exposure(exchange: ServiceClient) -> tuple[Any, str]:
    exposure = exchange.get("/exposure")
    rows = [
        [item["sector"], money(item["market_value"]), percent(item["weight"])]
        for item in exposure["sectors"]
    ]
    rows.append(["Cash", money(exposure["cash"]), percent(exposure["cash_weight"])])
    rows.append(["Total", money(exposure["total_value"]), percent(1)])
    text = table(["SECTOR", "MARKET VALUE", "WEIGHT"], rows, {1, 2})
    return exposure, f"{text}\n\nWeights are shares of total portfolio value, cash included."


def show_orders(exchange: ServiceClient) -> tuple[Any, str]:
    orders = exchange.get("/orders")
    if not orders:
        return orders, "No orders yet."
    rows = [
        [
            str(item["id"]),
            clock_time(item["ts"]),
            item["side"].upper(),
            f"{item['quantity']:,}",
            item["symbol"],
            item["status"].upper(),
            "-" if item["price"] is None else money(item["price"]),
            "-" if item["notional"] is None else money(item["notional"]),
            item["rejection_detail"] or "",
        ]
        for item in orders
    ]
    headers = ["ID", "TIME", "SIDE", "QTY", "SYMBOL", "STATUS", "PRICE", "NOTIONAL", "REASON"]
    return orders, table(headers, rows, {0, 3, 6, 7})


def place_order(side: str) -> Callable[[ServiceClient, argparse.Namespace], tuple[Any, str]]:
    def place(exchange: ServiceClient, args: argparse.Namespace) -> tuple[Any, str]:
        payload = {"symbol": args.symbol, "side": side, "quantity": args.quantity}
        order = exchange.post("/orders", payload)
        text = (
            f"Filled order {order['id']}: {side.upper()} {order['quantity']:,} {order['symbol']} "
            f"at {money(order['price'])}, notional {money(order['notional'])}"
        )
        return order, text

    return place


def without_args(
    command: Callable[[ServiceClient], tuple[Any, str]],
) -> Callable[[ServiceClient, argparse.Namespace], tuple[Any, str]]:
    return lambda exchange, _: command(exchange)


COMMANDS: dict[str, Callable[[ServiceClient, argparse.Namespace], tuple[Any, str]]] = {
    "instruments": without_args(show_instruments),
    "positions": without_args(show_positions),
    "exposure": without_args(show_exposure),
    "orders": without_args(show_orders),
    "buy": place_order("buy"),
    "sell": place_order("sell"),
}


def build_parser() -> argparse.ArgumentParser:
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument(
        "--json", action="store_true", help="print the raw JSON response instead of text"
    )
    parser = argparse.ArgumentParser(
        prog="trade",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def add(name: str, summary: str, details: str) -> argparse.ArgumentParser:
        return commands.add_parser(
            name,
            parents=[output],
            help=summary,
            description=f"{summary}\n\n{details}",
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )

    add(
        "instruments",
        "List tradable instruments.",
        "Shows symbol, company name, sector, current price and lot size.\n"
        "Order quantities must be a positive multiple of the lot size.",
    )
    add(
        "positions",
        "Show the fund's holdings, cash and total portfolio value.",
        "Market value = quantity x current price. Total value = cash + all market values.",
    )
    add(
        "exposure",
        "Show market value and portfolio weight per sector.",
        "Weight = sector market value / total portfolio value (cash included).",
    )
    add(
        "orders",
        "List every order placed so far, filled or rejected.",
        "Rejected orders show the reason they were rejected.",
    )
    for side, verb in (("buy", "Buy"), ("sell", "Sell")):
        order_parser = add(
            side,
            f"{verb} shares with a market order.",
            f"Example: trade {side} AAPX 100\n\n{ORDER_RULES}",
        )
        order_parser.add_argument("symbol", help="instrument symbol, e.g. AAPX")
        order_parser.add_argument(
            "quantity", type=int, help="number of shares, a multiple of the lot size"
        )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    exchange = ServiceClient(
        "exchange", os.environ.get(EXCHANGE_URL_VARIABLE, DEFAULT_EXCHANGE_URL)
    )
    try:
        payload, text = COMMANDS[args.command](exchange, args)
    except ServiceCallError as failure:
        if args.json:
            print(json.dumps(failure.body, indent=2))
        else:
            print(f"Error ({failure.error}): {failure.detail}", file=sys.stderr)
        return 1
    except ServiceUnavailable as failure:
        print(f"Error: {failure}", file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2) if args.json else text)
    return 0
