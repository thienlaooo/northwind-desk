# Harbor notes

Facts Northwind Desk relies on, checked against **Harbor 0.28.0** (`uv tool install harbor==0.28.0`) on 2026-12-06.
Each fact names its source: a docs page, a file in the installed package (`harbor/...`, line numbers for 0.28.0), or an experiment run here (see [Experiments](#experiments)).
Re-check this page when upgrading Harbor.

## Task folder

| Path | Notes | Source |
|---|---|---|
| `instruction.md` | What the agent reads. | [tasks/overview](https://docs.harborframework.com/tasks/overview.md) |
| `task.toml` | Configuration, `schema_version = "1.4"`. | [tasks/configuration](https://docs.harborframework.com/tasks/configuration) |
| `environment/Dockerfile` | Builds `main`. May be omitted if `[environment].docker_image` is set. | [tasks/environment](https://docs.harborframework.com/tasks/environment) |
| `environment/docker-compose.yaml` | Sidecars; merged on top of Harbor's base compose. | [tasks/multi-container](https://docs.harborframework.com/tasks/multi-container.md) |
| `solution/solve.sh` | Optional; required for the oracle agent. Copied to `/solution`. | [tasks/solution](https://docs.harborframework.com/tasks/solution) |
| `tests/test.sh` | Required verifier entrypoint. Copied to `/tests` after the agent finishes. | [tasks/verifier](https://docs.harborframework.com/tasks/verifier), `harbor/verifier/verifier.py:207-226` |

`harbor task init org/name` scaffolds a task; its default uses a **separate** verifier with `tests/Dockerfile`, which does not fit us (see below).
`harbor lint <task>` statically checks a task.

## `task.toml` fields we use

```toml
schema_version = "1.4"

[task]
name = "northwind/rebalance-0001"

[verifier]
timeout_sec = 600.0          # default 600
network_mode = "no-network"  # override for the verify phase
user = "root"                # optional

[agent]
timeout_sec = 1800.0         # default: none
network_mode = "allowlist"   # override for agent.run(), not agent.setup()
allowed_hosts = ["api.anthropic.com"]
user = "agent"               # optional

[environment]
network_mode = "public"      # baseline: "public" | "no-network" | "allowlist"; default "public"
build_timeout_sec = 600.0
cpus = 1
memory_mb = 2048
storage_mb = 10240

[solution.env]
```

Source: [tasks/configuration](https://docs.harborframework.com/tasks/configuration), [tasks/network-policies](https://docs.harborframework.com/tasks/network-policies.md); fields confirmed by running the probe tasks.

## Compose and the `main` service

- Harbor merges files in this order: its base (`build` or `prebuilt`), then `environment/docker-compose.yaml`, then generated overlays. `harbor/environments/docker/docker.py:403-477`.
- Base for a Dockerfile task: `main: {build: {context: ${CONTEXT_DIR}}, pull_policy: build, command: ["sh","-c","sleep infinity"]}`. `harbor/environments/docker/docker-compose-build.yaml`.
- `main` is reserved for the agent; every other service is a sidecar. `depends_on: {svc: {condition: service_healthy}}` on `main` works (probe).
- Compose backends: docker, podman, ec2 natively; **modal** and others via Docker-in-Docker. [tasks/multi-container](https://docs.harborframework.com/tasks/multi-container.md).

## Networking (Docker backend)

When any phase uses `no-network` or `allowlist`, Harbor adds an egress-control sidecar (nftables plus a proxy) and moves `main` and every compose service **without explicit `networks`/`network_mode`** into that sidecar's network namespace. `harbor/environments/docker/docker.py:425-435, 525-560`; `harbor/environments/docker/harbor-docker-egress-control-sidecar/bin/network-policy:57-82`.

Consequences, measured with the probe ([Experiments](#experiments)):

| Setup | Sidecar by name | Sidecar via `localhost` | Allowed host | Other internet |
|---|---|---|---|---|
| all phases `public` | yes | no | yes | yes |
| `no-network`, sidecar default networking | **no** | **yes** | no | no |
| `no-network`, sidecar with explicit `networks` | no | no | no | no |
| `allowlist = ["echo"]`, sidecar with explicit `networks` | **yes** (through the proxy) | no | n/a | no |
| env `public`, agent `allowlist`, verifier `no-network`: agent phase | no | **yes** | **yes** | **no** |
| same: verifier phase | no | **yes** | no | no |

- Under a restricted policy, sidecars share one network namespace, so **each service needs its own port** and is reached at `http://localhost:<port>`.
- Local traffic is always allowed (`fib daddr type local accept`), so the allowlist only governs the internet.
- Service names can also work under `allowlist`: if the sidecar declares explicit `networks` and its name is in `allowed_hosts`, the egress proxy lets the connection through (measured). We use `localhost` instead; see `docs/decisions.md`.
- `allowlist` needs the kernel's `CONFIG_NFT_FIB_INET`. OrbStack's kernel (`7.0.14-orbstack`) has it. The first probe run failed with "network_mode='allowlist' is not supported by EnvironmentType.DOCKER", probably because Harbor's kernel check ran while `alpine:3.23.4` was still being pulled. The same task passed on a rerun once the image was present.
- Modal enforces policy on the outer sandbox and keeps "internal connectivity" ([tasks/network-policies](https://docs.harborframework.com/tasks/network-policies.md)). **Not yet verified** whether `localhost` or service names work there (M6.2).

## Verifier

- `tests/` is uploaded to `/tests`, then `/tests/test.sh` runs; stdout goes to `/logs/verifier/test-stdout.txt`. `harbor/verifier/verifier.py:207-266`, `harbor/models/trial/paths.py:267-271`.
- `environment_mode = "shared"` (the default when no `[verifier.environment]` is given) runs it in `main` after the agent. `"separate"` starts a fresh container from `tests/Dockerfile`; in the probe that container reached **no** sidecar and **none** of the agent's files.
- Reward files: `/logs/verifier/reward.json` wins over `reward.txt`. `harbor/verifier/verifier.py:299-310`.
- `reward.json` must be a **flat object of finite numbers**. Nested objects and strings are rejected with `VerifierOutputParseError`. `harbor/verifier/verifier.py:91-124`.
- No reward file raises `RewardFileNotFoundError`, which makes the trial an error, not a 0. `harbor/verifier/verifier.py:303-308`.
- Job metrics: with one reward key, `mean` is `{"mean": x}`; with several keys, each key is averaged separately across trials. `harbor/metrics/base.py:14-35`.

## Agents

| Name | What it does | Source |
|---|---|---|
| `oracle` | Uploads `solution/` to `/solution` and runs `solve.sh` in the task's working directory with `solution.env`; its output is saved to `agent/oracle.txt`. | `harbor/agents/oracle.py:95-145`, probe |
| `nop` | `setup` and `run` do nothing, so it is the do-nothing baseline. | `harbor/agents/nop.py:20-32` |
| `claude-code` | Installed agent (Claude Code 2.1.337 in our run); needs an API key and network access to its API during the agent phase. Harbor sets `disable_web_search` automatically under a restricted policy. | `harbor/models/agent/name.py:8`, real run |

### Non-Anthropic models through OpenRouter

- `-m openrouter/<model-id>` makes `claude-code` talk to OpenRouter's Anthropic-compatible endpoint `https://openrouter.ai/api` with `OPENROUTER_API_KEY`. `harbor/agents/agent_auth_resolution.py:234-243`, `harbor/agents/installed/claude_code.py:218-320`.
- The agent-phase allowlist needs `openrouter.ai`; no other host was required in the real run (Claude Code started, worked and finished with only that host reachable).
- `agent_result.cost_usd` is `null` for OpenRouter models. Claude Code's own `total_cost_usd` in `agent/claude-code.txt` is computed with Claude prices and is wrong for other models; use token counts times the OpenRouter price, or OpenRouter's activity page.
- The trajectory Claude Code produces is `ATIF-v1.7` (valid; Harbor accepts v1.0–v1.8).

```bash
harbor run -p tasks/examples/rebalance-0001 -a claude-code -m openrouter/deepseek/deepseek-v4.1-flash --env-file .env -o jobs
```

## Running

```bash
harbor run -p <task-or-dataset-dir> -a oracle -o jobs --job-name <name>   # -n concurrency, -k attempts, -e backend, -m model
```

Default output directory: `jobs/`. `harbor/models/job/config.py:516`.

```text
jobs/<job-name>/
├── config.json  lock.json  result.json  job.log
└── <task>__<id>/            one trial
    ├── config.json  lock.json  result.json  trial.log
    ├── agent/               /logs/agent (oracle.txt, trajectory.json for ATIF agents)
    ├── verifier/            /logs/verifier (reward.json, test-stdout.txt)
    └── artifacts/manifest.json
```

Observed in the probe runs. The source docstring says `results.json`; the real file is `result.json`.
The trial `result.json` holds `verifier_result.rewards`, `exception_info`, `agent_result`, timing fields and `task_checksum`.

### Interview model runs

Start OrbStack on macOS and select its Docker-compatible context. Build the current Northwind images before running the two models locally in Harbor.

```bash
export DOCKER_CONTEXT=orbstack
make images
./scripts/run_models.sh --seed 1 deepseek/deepseek-v4.1-flash openai/gpt-oss-120b
```

The runner uses Harbor 0.28.0 and reads `OPENROUTER_API_KEY` from the environment or local `.env`. Set the key’s spending cap in OpenRouter before starting. The runner checks that the cap exists and has remaining budget. [OpenRouter key settings](https://openrouter.ai/settings/keys)

The runner prints a summary for each attempt and checks both task checksums match. Each `jobs/model-runs/rebalance-<seed>-<suffix>/` batch keeps the generated task and two Harbor job folders, `model-1` and `model-2`. Keep those job folders for ingestion. A trial with reward zero can still be a complete replay. For each trial, the runner requires a trajectory with steps, the verifier reward and checks, and the `exchange`, `mail`, and `chat` event files under `verifier/events/`.

## Trajectories (ATIF)

The current schema is `ATIF-v1.8`; Harbor accepts v1.0–v1.8. The file is `agent/trajectory.json`, with steps carrying `step_id`, `source`, `message`, `tool_calls[{tool_call_id, function_name, arguments}]` and `observation.results[{source_call_id, content}]`. Validate with `python -m harbor.utils.trajectory_validator <file>`. [agents/atif](https://docs.harborframework.com/agents/atif.md).

## Experiments

The probe was a throwaway task: a `python:3.12-slim` `main` plus one `echo` sidecar (`python -m http.server 8000`) gated by `depends_on: service_healthy`. Both `solve.sh` (agent phase) and `test.sh` (verifier phase) tried `http://echo:8000/`, `http://localhost:8000/`, `https://pypi.org/simple/` and `https://example.com/`, and `test.sh` wrote the results as numeric keys in `reward.json`. Each variant was run with `harbor run -a oracle` on OrbStack. The table in [Networking](#networking-docker-backend) is copied from those `result.json` files.
