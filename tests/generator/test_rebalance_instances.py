import re
from decimal import Decimal

import pytest
from generator.rebalance import RebalanceKnobs, build_instance, render

SEEDS = range(1, 301)


@pytest.mark.parametrize("seed", SEEDS)
def test_instance_has_one_exact_answer(seed: int) -> None:
    instance = build_instance(seed, RebalanceKnobs())
    total = instance.total_value
    unit = Decimal(instance.lot_value)
    target = Decimal(instance.target_percent) / 100
    restricted_tech = [
        h for h in instance.holdings if h.sector == "Technology" and h.symbol in instance.restricted
    ]
    sellable_tech = [
        h
        for h in instance.holdings
        if h.sector == "Technology" and h.symbol not in instance.restricted
    ]

    assert total == unit * instance.total_lots
    assert instance.cash > 0
    assert instance.tech_value / total > target + Decimal("0.005")
    assert (instance.tech_value - unit * instance.sale_lots) / total == target
    assert (instance.tech_value - unit * (instance.sale_lots - 1)) / total > target + Decimal(
        "0.005"
    )
    assert len(restricted_tech) == 1
    assert restricted_tech[0].value <= target * total
    assert all(h.price * h.lot_size == unit for h in sellable_tech)
    assert sum(h.quantity // h.lot_size for h in sellable_tech) >= instance.sale_lots
    assert instance.sale_lots > instance.limit_lots
    assert any(h.quantity == 0 and h.symbol in instance.restricted for h in instance.holdings)


@pytest.mark.parametrize("seed", range(1, 61))
def test_request_wording_is_parseable_by_the_reference_solution(seed: int) -> None:
    mail = render(seed, RebalanceKnobs()).contents["environment/seed/mail.json"]
    instance = build_instance(seed, RebalanceKnobs())

    match = re.search(r"technology.*?at most (\d+(?:\.\d+)?)%", mail, re.I | re.S)

    assert match is not None
    assert int(match.group(1)) == instance.target_percent


@pytest.mark.parametrize(
    "knobs",
    [RebalanceKnobs(3, 1, 0), RebalanceKnobs(8, 6, 4)],
)
def test_knob_extremes_still_build(knobs: RebalanceKnobs) -> None:
    instance = build_instance(7, knobs)

    tech = [h for h in instance.holdings if h.sector == "Technology"]
    assert len(tech) == knobs.tech_instruments
    assert len(instance.holdings) == knobs.tech_instruments + knobs.other_instruments + 1


@pytest.mark.parametrize(
    ("knobs", "message"),
    [
        (RebalanceKnobs(tech_instruments=2), "tech_instruments"),
        (RebalanceKnobs(other_instruments=7), "other_instruments"),
        (RebalanceKnobs(distractors=5), "distractors"),
    ],
)
def test_invalid_knobs_are_rejected(knobs: RebalanceKnobs, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        build_instance(1, knobs)
