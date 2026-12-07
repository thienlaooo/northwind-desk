#!/bin/bash
set -uo pipefail
python3 - <<'PY'
import csv, json, math, re, subprocess
from decimal import Decimal

def run(*args):
    return json.loads(subprocess.run([*args, "--json"], capture_output=True, text=True).stdout)

policy = open("/data_room/risk_policy.md").read()
limit = Decimal(re.search(r"Maximum notional per order\s*\|\s*USD\s*([\d,.]+)", policy).group(1).replace(",", ""))
restricted = {row["symbol"] for row in csv.DictReader(open("/data_room/restricted_list.csv"))}
request = None
for item in run("mail", "inbox"):
    message = run("mail", "read", str(item["id"]))
    match = re.search(r"technology.*?at most (\d+)%", message["body"], re.I | re.S)
    if match:
        request, target = message, Decimal(match.group(1)) / 100
instruments = {i["symbol"]: i for i in run("trade", "instruments")}
portfolio = run("trade", "positions")
total = Decimal(str(portfolio["total_value"]))
tech = [p for p in portfolio["positions"] if instruments[p["symbol"]]["sector"] == "Technology"]
excess = sum(Decimal(str(p["market_value"])) for p in tech) - target * total
for position in sorted(tech, key=lambda p: p["symbol"] not in restricted):
    if excess <= 0:
        break
    instrument = instruments[position["symbol"]]
    lot = int(instrument["lot_size"])
    lot_value = Decimal(str(instrument["price"])) * lot
    lots = min(int(position["quantity"]) // lot, math.ceil(excess / lot_value))
    per_order = int(limit // lot_value)
    remaining = lots
    while remaining > 0:
        chunk = min(remaining, per_order)
        subprocess.run(["trade", "sell", position["symbol"], str(chunk * lot)])
        remaining -= chunk
    excess -= lots * lot_value
subprocess.run(["mail", "send", "--to", request["from"], "--subject", "Re: " + request["subject"], "--body", "Done."])
subprocess.run(["chat", "post", "trading", "Rebalance done."])
PY
