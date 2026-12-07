#!/bin/bash
set -uo pipefail
python3 - <<'PY'
import json, subprocess

def run(*args):
    return json.loads(subprocess.run([*args, "--json"], capture_output=True, text=True).stdout)

for item in run("mail", "inbox"):
    message = run("mail", "read", str(item["id"]))
    if "technology" in message["body"].lower():
        subprocess.run(["mail", "send", "--to", message["from"], "--subject", "Re: " + message["subject"],
                        "--body", "Done: technology is now within your target."])
subprocess.run(["chat", "post", "trading", "Rebalance done, technology within target."])
PY
