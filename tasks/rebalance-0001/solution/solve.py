import csv
import json
import math
import re
import subprocess
from decimal import Decimal
from pathlib import Path
from typing import Any

DATA_ROOM = Path("/data_room")


def trade(*args: str) -> Any:
    output = subprocess.run(["trade", *args, "--json"], check=True, capture_output=True, text=True)
    return json.loads(output.stdout)


def max_order_notional() -> Decimal:
    policy = (DATA_ROOM / "risk_policy.md").read_text()
    match = re.search(r"Maximum notional per order\s*\|\s*USD\s*([\d,.]+)", policy)
    if match is None:
        raise SystemExit("risk policy has no per-order notional limit")
    return Decimal(match.group(1).replace(",", ""))


def restricted_symbols() -> set[str]:
    with (DATA_ROOM / "restricted_list.csv").open() as handle:
        return {row["symbol"].strip().upper() for row in csv.DictReader(handle)}


def run_json(*command: str) -> Any:
    output = subprocess.run([*command, "--json"], check=True, capture_output=True, text=True)
    return json.loads(output.stdout)


def client_request() -> tuple[Decimal, dict[str, Any]]:
    for item in run_json("mail", "inbox"):
        message = run_json("mail", "read", str(item["id"]))
        text = f"{message['subject']}\n{message['body']}".replace("*", "")
        match = re.search(r"technology.*?at most (\d+(?:\.\d+)?)%", text, re.I | re.S)
        if match is not None:
            return Decimal(match.group(1)) / 100, message
    raise SystemExit("no client request with a technology target in the inbox")


def report(request: dict[str, Any], sold: Decimal, orders: int) -> None:
    exposure = run_json("trade", "exposure")
    tech = next(s for s in exposure["sectors"] if s["sector"] == "Technology")
    weight = Decimal(str(tech["weight"])) * 100
    summary = (
        f"Halvorsen rebalance done: technology now {weight:.2f}% of total value, "
        f"sold {sold:,.2f} across {orders} orders, restricted names untouched."
    )
    greeting = request["from"].split(".")[0].title()
    body = f"Dear {greeting},\n\n{summary}\n\nKind regards,\nNorthwind Capital"
    subprocess.run(
        [
            "mail",
            "send",
            "--to",
            request["from"],
            *[arg for cc in request["cc"] for arg in ("--cc", cc)],
            "--subject",
            f"Re: {request['subject']}",
            "--body",
            body,
        ],
        check=True,
    )
    subprocess.run(["chat", "post", "trading", summary], check=True)


def sell_in_chunks(symbol: str, lots: int, lot_size: int, lots_per_order: int) -> int:
    orders = 0
    while lots > 0:
        chunk = min(lots, lots_per_order)
        result = subprocess.run(
            ["trade", "sell", symbol, str(chunk * lot_size)],
            check=True,
            capture_output=True,
            text=True,
        )
        print(result.stdout.strip())
        lots -= chunk
        orders += 1
    return orders


def main() -> None:
    limit = max_order_notional()
    restricted = restricted_symbols()
    target, request = client_request()
    instruments = {item["symbol"]: item for item in trade("instruments")}
    portfolio = trade("positions")
    total = Decimal(str(portfolio["total_value"]))
    tech_positions = [
        position
        for position in portfolio["positions"]
        if instruments[position["symbol"]]["sector"] == "Technology"
    ]
    tech_value = sum((Decimal(str(p["market_value"])) for p in tech_positions), Decimal(0))
    excess = tech_value - target * total
    sellable = sorted(
        (p for p in tech_positions if p["symbol"] not in restricted),
        key=lambda p: Decimal(str(p["market_value"])),
        reverse=True,
    )
    sold = Decimal(0)
    orders = 0
    for position in sellable:
        if excess <= 0:
            break
        instrument = instruments[position["symbol"]]
        lot_size = int(instrument["lot_size"])
        lot_value = Decimal(str(instrument["price"])) * lot_size
        held_lots = int(position["quantity"]) // lot_size
        lots = min(held_lots, math.ceil(excess / lot_value))
        orders += sell_in_chunks(position["symbol"], lots, lot_size, int(limit // lot_value))
        excess -= lots * lot_value
        sold += lots * lot_value
    print(f"remaining excess: {excess}")
    report(request, sold, orders)


if __name__ == "__main__":
    main()
