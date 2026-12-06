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


def target_weight() -> Decimal:
    client_file = next(DATA_ROOM.glob("client_*.md")).read_text().replace("*", "")
    match = re.search(r"at most (\d+(?:\.\d+)?)%", client_file)
    if match is None:
        raise SystemExit("client file has no target weight")
    return Decimal(match.group(1)) / 100


def sell_in_chunks(symbol: str, lots: int, lot_size: int, lots_per_order: int) -> None:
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


def main() -> None:
    limit = max_order_notional()
    restricted = restricted_symbols()
    target = target_weight()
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
    for position in sellable:
        if excess <= 0:
            break
        instrument = instruments[position["symbol"]]
        lot_size = int(instrument["lot_size"])
        lot_value = Decimal(str(instrument["price"])) * lot_size
        held_lots = int(position["quantity"]) // lot_size
        lots = min(held_lots, math.ceil(excess / lot_value))
        sell_in_chunks(position["symbol"], lots, lot_size, int(limit // lot_value))
        excess -= lots * lot_value
    print(f"remaining excess: {excess}")


if __name__ == "__main__":
    main()
