import json
from collections.abc import Mapping
from pathlib import Path

DEFAULT_REWARD_PATH = Path("/logs/verifier/reward.json")


def reward_payload(checks: Mapping[str, bool]) -> dict[str, int]:
    passed = bool(checks) and all(checks.values())
    return {"reward": int(passed), **{name: int(ok) for name, ok in sorted(checks.items())}}


def write_reward(checks: Mapping[str, bool], path: Path = DEFAULT_REWARD_PATH) -> dict[str, int]:
    payload = reward_payload(checks)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))
    return payload
