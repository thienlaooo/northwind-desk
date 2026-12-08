# Northwind Desk

Northwind Desk is a Harbor benchmark for evaluating an AI agent in the role of an analyst at a fictional fund. In the Rebalance task, the agent must reduce technology exposure, follow trade restrictions and notional limits, email the client, and update the trading channel. A verifier derives the reward from service state and audit logs.

```text
Harbor trial → trade, mail, chat → FastAPI sidecars with audit logs
     ↓
ATIF trajectory + verifier checks + service events
     ↓
runlog push → FastAPI → PostgreSQL → browser replay
```

## Run the replay locally

The local stack uses Python 3.12, `uv`, and a Compose-compatible runtime. On macOS, start OrbStack and select its context. The committed fixture is an excerpt of the real GPT-OSS trial and works without a model API key.

```bash
export DOCKER_CONTEXT=orbstack
export RUNLOG_API_KEY=runlog-local-key
uv sync --locked
make dev
uv run --locked runlog push tests/fixtures/runlog
```

Open the run list, then select the GPT-OSS attempt. The replay shows individual verifier checks and puts agent steps beside audit events. Each lane displays its source clock. [Local run list](http://127.0.0.1:8010/) · [Manual testing guide](docs/manual-testing/runlog.md)

## Generate two complete runs

Install Harbor 0.28.0 and set a spending cap on your `OPENROUTER_API_KEY` before launching the models. Set the key in the environment or `.env`.

```bash
uv tool install harbor==0.28.0
make images
./scripts/run_models.sh --seed 1 deepseek/deepseek-v4.1-flash openai/gpt-oss-120b
```

Pass the batch folder printed by the runner to `uv run --locked runlog push`. Both runs use the same task checksum and stay under `jobs/model-runs/`. [Harbor setup notes](docs/harbor-notes.md#interview-model-runs)

## What happened on seed 1

| Model | Reward | Agent steps | Service events | Outcome |
| --- | ---: | ---: | ---: | --- |
| DeepSeek V4.1 Flash | 1 | 19 | 40 | Passed all seven checks. |
| GPT-OSS 120B | 0 | 24 | 11 | Reached the exposure target and emailed the client. The trading channel received no summary. |

These are two observed attempts. The quality suite separately runs the reference solution, a do-nothing agent, and deliberate shortcuts. Use `make oracle N=20` for the full local Rebalance sample. [Model run evidence](https://github.com/thienlaooo/northwind-desk/pull/58)

## Retry behavior under load

On a fresh OrbStack development stack, the same two real runs were submitted 200 times at each concurrency level. After each batch, the verification script found exactly two trials and compared all 43 agent steps and 51 service events with the source artifacts.

| Workers | Requests | Inserts | Duplicate submissions | Errors | p95 latency |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 200 | 2 | 198 | 0 | 43.38 ms |
| 32 | 200 | 0 | 200 | 0 | 117.33 ms |

Run `uv run --locked python scripts/stress_runlog.py <batch>` against the local stack to reproduce the check. Point `--url` at an empty test stack to observe the initial inserts. The numbers above measure local retry traffic for these two runs. The integration tests also force a timeline write to fail and confirm the transaction rolls back.

## AI-assisted development

Claude Code and Codex helped implement the project. The PRs include terminal evidence and limitations for review. For ingestion, the tests exercise authentication, concurrent retries on PostgreSQL, and recovery after an invalid timeline write.

## Scope

The interview PoC supports Rebalance and a loopback-only replay stack. A graphical desktop, more generated tasks, cloud batches, centralized artifact storage, and a production review workflow are future work. [Project specification](docs/SPEC.md)
