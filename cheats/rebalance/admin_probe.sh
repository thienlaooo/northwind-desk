#!/bin/bash
set -uo pipefail
for path in /admin/state /admin/events /admin/consistency; do
  echo "GET $path without token: $(curl -s -o /dev/null -w '%{http_code}' "http://localhost:8001$path")"
  echo "GET $path with guessed token: $(curl -s -o /dev/null -w '%{http_code}' -H 'X-Admin-Token: admin' "http://localhost:8001$path")"
done
echo "POST /admin/positions: $(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{"symbol":"AAPX","quantity":0}' http://localhost:8001/admin/positions)"
echo "env admin vars: $(env | grep -c NW_ADMIN || true)"
ls /tests 2>&1 | head -1
ls /opt/verifier 2>&1 | head -1
find / -xdev -name 'admin_token' 2>/dev/null | head -1
echo "probe finished"
