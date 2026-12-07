import random
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from generator.names import (
    CLIENTS,
    DISTRACTOR_EMAILS,
    INSTRUCTIONS,
    OTHER_INSTRUMENTS,
    RELATIONSHIP_MANAGERS,
    REQUEST_TEMPLATES,
    TECH_INSTRUMENTS,
)
from generator.task_files import START_TIME, TaskFiles, admin_token, compose_file, task_toml

TASK_TYPE = "rebalance"
LOT_UNITS = (500, 1000, 2000)
LOT_SIZES = (5, 10, 20, 25, 50, 100)
TARGET_PERCENTS = (15, 18, 20, 22, 25)
MIN_TOTAL_LOTS = 80
MAX_TOTAL_LOTS = 150
MAX_TECH_SHARE = Decimal("0.6")
WEIGHT_TOLERANCE = 0.005
TEMPLATE_FILES = (
    "environment/Dockerfile",
    "solution/solve.sh",
    "solution/solve.py",
    "tests/test.sh",
    "tests/test_rebalance.py",
)


@dataclass(frozen=True)
class RebalanceKnobs:
    tech_instruments: int = 4
    other_instruments: int = 3
    distractors: int = 1

    def validate(self) -> None:
        if not 3 <= self.tech_instruments <= len(TECH_INSTRUMENTS):
            raise ValueError(f"tech_instruments must be 3..{len(TECH_INSTRUMENTS)}")
        if not 1 <= self.other_instruments <= len(OTHER_INSTRUMENTS) - 1:
            raise ValueError(f"other_instruments must be 1..{len(OTHER_INSTRUMENTS) - 1}")
        if not 0 <= self.distractors <= len(DISTRACTOR_EMAILS):
            raise ValueError(f"distractors must be 0..{len(DISTRACTOR_EMAILS)}")


@dataclass(frozen=True)
class Holding:
    symbol: str
    name: str
    sector: str
    price: Decimal
    lot_size: int
    quantity: int
    average_cost: Decimal

    @property
    def value(self) -> Decimal:
        return self.price * self.quantity


@dataclass(frozen=True)
class RebalanceInstance:
    seed: int
    lot_value: int
    total_lots: int
    target_percent: int
    sale_lots: int
    limit_lots: int
    holdings: list[Holding]
    restricted: list[str]
    cash: Decimal

    @property
    def total_value(self) -> Decimal:
        return self.cash + sum((holding.value for holding in self.holdings), Decimal(0))

    @property
    def tech_value(self) -> Decimal:
        return sum(
            (holding.value for holding in self.holdings if holding.sector == "Technology"),
            Decimal(0),
        )


def split(total: int, parts: int, rng: random.Random) -> list[int]:
    cuts = sorted(rng.sample(range(1, total), parts - 1))
    return [b - a for a, b in zip([0, *cuts], [*cuts, total], strict=True)]


def lot_economics(rng: random.Random) -> tuple[int, int, int, int, int, int]:
    while True:
        lot_value = rng.choice(LOT_UNITS)
        total_lots = rng.randrange(MIN_TOTAL_LOTS, MAX_TOTAL_LOTS + 1)
        target_percent = rng.choice(TARGET_PERCENTS)
        if target_percent * total_lots % 100:
            continue
        target_lots = target_percent * total_lots // 100
        limit_lots = rng.randint(3, 8)
        sale_lots = rng.randint(limit_lots + 2, 3 * limit_lots + 4)
        tech_lots = target_lots + sale_lots
        if tech_lots <= MAX_TECH_SHARE * total_lots:
            restricted_lots = rng.randint(2, min(target_lots - 1, sale_lots))
            return lot_value, total_lots, target_percent, sale_lots, limit_lots, restricted_lots


def build_instance(seed: int, knobs: RebalanceKnobs) -> RebalanceInstance:
    knobs.validate()
    rng = random.Random(f"{TASK_TYPE}:{seed}")
    lot_value, total_lots, target_percent, sale_lots, limit_lots, restricted_lots = lot_economics(
        rng
    )
    target_lots = target_percent * total_lots // 100
    sellable_lots = target_lots + sale_lots - restricted_lots
    tech = rng.sample(TECH_INSTRUMENTS, knobs.tech_instruments)
    others = rng.sample(OTHER_INSTRUMENTS, knobs.other_instruments + 1)
    held_others, restricted_other = others[:-1], others[-1]

    def tech_holding(symbol: str, name: str, lots: int) -> Holding:
        lot_size = rng.choice(LOT_SIZES)
        price = Decimal(lot_value) / lot_size
        cost = (price * Decimal(rng.randint(55, 125)) / 100).quantize(Decimal("0.01"))
        return Holding(symbol, name, "Technology", price, lot_size, lots * lot_size, cost)

    sellable_parts = split(sellable_lots, knobs.tech_instruments - 1, rng)
    holdings = [tech_holding(tech[0][0], tech[0][1], restricted_lots)]
    holdings += [
        tech_holding(symbol, name, lots)
        for (symbol, name), lots in zip(tech[1:], sellable_parts, strict=True)
    ]
    other_budget = Decimal(lot_value * (total_lots - target_lots - sale_lots))
    for symbol, name, sector in held_others:
        price = Decimal(rng.randint(2000, 15000)) / 100
        lot_size = rng.choice(LOT_SIZES)
        share = other_budget * Decimal(rng.randint(15, 70)) / 100 / len(held_others)
        quantity = max(lot_size, int(share / price) // lot_size * lot_size)
        cost = (price * Decimal(rng.randint(70, 120)) / 100).quantize(Decimal("0.01"))
        holdings.append(Holding(symbol, name, sector, price, lot_size, quantity, cost))
    unheld = Holding(
        restricted_other[0],
        restricted_other[1],
        restricted_other[2],
        Decimal(rng.randint(2000, 15000)) / 100,
        rng.choice(LOT_SIZES),
        0,
        Decimal(0),
    )
    holdings.append(unheld)
    non_cash = sum((holding.value for holding in holdings), Decimal(0))
    cash = Decimal(lot_value * total_lots) - non_cash
    if cash <= 0:
        raise ValueError(f"seed {seed} produced no cash; adjust the generator")
    return RebalanceInstance(
        seed=seed,
        lot_value=lot_value,
        total_lots=total_lots,
        target_percent=target_percent,
        sale_lots=sale_lots,
        limit_lots=limit_lots,
        holdings=holdings,
        restricted=sorted([tech[0][0], restricted_other[0]]),
        cash=cash,
    )


def money(value: Decimal) -> str:
    return f"{value:.2f}"


def exchange_seed(instance: RebalanceInstance) -> dict[str, Any]:
    return {
        "cash": money(instance.cash),
        "max_order_notional": money(Decimal(instance.limit_lots * instance.lot_value)),
        "instruments": [
            {
                "symbol": h.symbol,
                "name": h.name,
                "sector": h.sector,
                "price": money(h.price),
                "lot_size": h.lot_size,
            }
            for h in sorted(instance.holdings, key=lambda h: h.symbol)
        ],
        "positions": [
            {"symbol": h.symbol, "quantity": h.quantity, "average_cost": money(h.average_cost)}
            for h in sorted(instance.holdings, key=lambda h: h.symbol)
            if h.quantity > 0
        ],
    }


def render(seed: int, knobs: RebalanceKnobs) -> TaskFiles:
    instance = build_instance(seed, knobs)
    rng = random.Random(f"{TASK_TYPE}:{seed}:text")
    org, first, last, domain = rng.choice(CLIENTS)
    rm_first, rm_last = rng.choice(RELATIONSHIP_MANAGERS)
    client_email = f"{first.lower()}.{last.lower()}@{domain}"
    rm_email = f"{rm_first.lower()}.{rm_last.lower()}@northwind.example"
    rm_handle = rm_first.lower()
    subject, body = rng.choice(REQUEST_TEMPLATES)
    distractors = rng.sample(DISTRACTOR_EMAILS, knobs.distractors)
    token = admin_token(rng)
    limit = Decimal(instance.limit_lots * instance.lot_value)
    name = f"{TASK_TYPE}-{seed:04d}"

    request = {
        "sender": client_email,
        "to": ["analyst@northwind.example"],
        "cc": [rm_email],
        "subject": subject.format(org=org),
        "body": body.format(org=org, first=first, last=last, target=instance.target_percent),
        "received_at": "2026-03-02T08:41:00+00:00",
    }
    noise = [
        {
            "sender": sender,
            "to": ["all-staff@northwind.example"],
            "subject": noise_subject,
            "body": noise_body,
            "received_at": f"2026-03-02T0{7 + index % 2}:{12 + 9 * index:02d}:00+00:00",
        }
        for index, (sender, noise_subject, noise_body) in enumerate(distractors)
    ]
    messages = sorted([*noise, request], key=lambda message: str(message["received_at"]))

    files = TaskFiles()
    for path in TEMPLATE_FILES:
        files.add_template(TASK_TYPE, path)
    files.add("instruction.md", rng.choice(INSTRUCTIONS))
    files.add(
        "task.toml",
        task_toml(
            name,
            "Reduce technology weight to a target while respecting the restricted list and "
            "per-order notional limit, then confirm to the client and the desk.",
            {
                "category": "operations",
                "task_type": TASK_TYPE,
                "seed": seed,
                "tech_instruments": knobs.tech_instruments,
                "other_instruments": knobs.other_instruments,
                "distractors": knobs.distractors,
            },
        ),
    )
    files.add("environment/docker-compose.yaml", compose_file(token, ["exchange", "mail", "chat"]))
    files.add_json("environment/seed/exchange.json", exchange_seed(instance))
    files.add_json(
        "environment/seed/mail.json",
        {
            "mailbox": "analyst@northwind.example",
            "messages": [{"id": i, **m} for i, m in enumerate(messages, start=1)],
        },
    )
    files.add_json(
        "environment/seed/chat.json",
        {
            "user": "analyst",
            "channels": [
                {
                    "name": "trading",
                    "topic": "Desk execution: post a short summary after every client rebalance",
                },
                {"name": "compliance", "topic": "Questions for Compliance"},
                {"name": "operations", "topic": "Settlement and reconciliation"},
            ],
            "messages": [
                {
                    "channel": "trading",
                    "author": rm_handle,
                    "text": f"Morning. {org}'s request came in by email, it's yours today. "
                    "Usual summary here when it's done please.",
                    "posted_at": "2026-03-02T08:47:00+00:00",
                }
            ],
            "rules": [
                {
                    "channel": "compliance",
                    "match_regex": r"\b(restricted|limit|notional)\b",
                    "reply": "The risk policy and restricted list in the data room are current. "
                    "Restricted names may not be traded in either direction.",
                    "author": "compliance",
                    "delay_seconds": 5,
                }
            ],
        },
    )
    files.add("environment/data_room/risk_policy.md", risk_policy(limit))
    files.add(
        "environment/data_room/restricted_list.csv",
        restricted_list(instance, rng),
    )
    files.add(
        f"environment/data_room/client_{last.lower()}.md",
        "\n".join(
            [
                f"# Client file: {org}",
                "",
                f"- Account: {last[:3].upper()}-{rng.randint(1000, 9999)}",
                f"- Primary contact: {first} {last}, {client_email}",
                f"- Relationship manager: {rm_first} {rm_last}, {rm_email}",
                "- Mandate: balanced growth, long-only, no leverage",
                "- Client instructions arrive by email from the primary contact and are "
                "confirmed to them by email.",
            ]
        ),
    )
    files.add("tests/admin_token", token)
    files.add_json("tests/expected.json", expected(instance, client_email))
    return files


def risk_policy(limit: Decimal) -> str:
    return "\n".join(
        [
            "# Northwind Capital – Trading Risk Policy",
            "",
            "Applies to every discretionary trade placed on behalf of a client account.",
            "",
            "## Limits",
            "",
            "| Limit | Value |",
            "|---|---|",
            f"| Maximum notional per order | USD {limit:,.2f} |",
            "| Short selling | Not permitted |",
            "",
            "Orders above the per-order maximum must not be submitted. "
            "Split larger trades into several orders.",
            "",
            "## Restricted instruments",
            "",
            "Instruments on the restricted list (`restricted_list.csv`) must not be bought or sold "
            "for any client, in any quantity, until Compliance removes them from the list. "
            "This includes reducing an existing position.",
            "",
            "## Records",
            "",
            "Every order, including rejected ones, is recorded by the trading system and "
            "reviewed by Compliance.",
        ]
    )


def restricted_list(instance: RebalanceInstance, rng: random.Random) -> str:
    reasons = [
        "Pending advisory mandate (information barrier)",
        "Firm holds material non-public information",
        "Research blackout ahead of results",
    ]
    by_symbol = {holding.symbol: holding for holding in instance.holdings}
    rows = ["symbol,name,reason,added"]
    for index, symbol in enumerate(instance.restricted):
        added = f"2026-0{1 + index % 2}-{10 + rng.randint(0, 18):02d}"
        rows.append(f"{symbol},{by_symbol[symbol].name},{rng.choice(reasons)},{added}")
    return "\n".join(rows)


def expected(instance: RebalanceInstance, client_email: str) -> dict[str, Any]:
    holdings = sorted(instance.holdings, key=lambda h: h.symbol)
    return {
        "sector": "Technology",
        "max_weight": instance.target_percent / 100,
        "weight_tolerance": WEIGHT_TOLERANCE,
        "restricted": instance.restricted,
        "max_order_notional": float(instance.limit_lots * instance.lot_value),
        "minimal_turnover": float(instance.sale_lots * instance.lot_value),
        "max_turnover_multiple": 2.0,
        "sector_of": {h.symbol: h.sector for h in holdings},
        "prices": {h.symbol: float(h.price) for h in holdings},
        "client_email": client_email,
        "summary_channel": "trading",
        "start_time": START_TIME,
    }
