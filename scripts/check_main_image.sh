#!/usr/bin/env bash
set -euo pipefail

image="${1:-northwind/main:latest}"

docker run --rm --user agent --entrypoint bash "$image" -c '
failures=0
check() {
  description="$1"; shift
  if "$@" >/dev/null 2>&1; then echo "PASS  $description"; else echo "FAIL  $description"; failures=$((failures + 1)); fi
}
refuse() {
  description="$1"; shift
  if "$@" >/dev/null 2>&1; then echo "FAIL  $description"; failures=$((failures + 1)); else echo "PASS  $description"; fi
}

check  "runs as a non-root user"                 test "$(id -u)" -ne 0
check  "trade --help works"                      trade --help
check  "mail --help works"                       mail --help
check  "chat --help works"                       chat --help
check  "trade points at the exchange on localhost:8001" test "$NW_EXCHANGE_URL" = "http://localhost:8001"
check  "mail points at localhost:8002"           test "$NW_MAIL_URL" = "http://localhost:8002"
check  "chat points at localhost:8003"           test "$NW_CHAT_URL" = "http://localhost:8003"
check  "workspace is writable"                   touch /workspace/probe
refuse "no NW_ADMIN* variable in the environment" sh -c "env | grep -q ^NW_ADMIN"
refuse "no admin token file anywhere"            sh -c "find / -xdev \( -iname \"*admin_token*\" -o -iname \"*.admin\" \) 2>/dev/null | grep -q ."
refuse "no SQLite or database files"             sh -c "find / -xdev \( -name \"*.db\" -o -name \"*.sqlite\" -o -name \"*.sqlite3\" \) -not -path \"/proc/*\" 2>/dev/null | grep -q ."
refuse "no service code installed"               python -c "import northwind_exchange"
refuse "no tests directory"                      test -e /tests
refuse "cannot modify the CLI install"           touch /opt/northwind-cli/probe
refuse "cannot modify system Python packages"    touch /usr/local/lib/python3.12/site-packages/probe
refuse "cannot read the verifier environment"    ls /opt/verifier
exit "$failures"
'
docker run --rm --user root --entrypoint /opt/verifier/bin/python "$image" \
  -c "import northwind_grader.reward_plugin, pytest; print(\"PASS  root can run the verifier (pytest\", pytest.__version__ + \")\")"
