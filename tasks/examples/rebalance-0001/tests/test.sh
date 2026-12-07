#!/bin/bash
mkdir -p /logs/verifier
echo '{"reward": 0}' > /logs/verifier/reward.json
/opt/verifier/bin/python -m northwind_grader.dump_events
/opt/verifier/bin/pytest -p northwind_grader.reward_plugin -p no:cacheprovider -rA /tests/test_rebalance.py
exit 0
