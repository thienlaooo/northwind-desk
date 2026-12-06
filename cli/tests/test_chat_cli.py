import time

import pytest
from northwind_cli.chat_cli import main


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_channels_table(chat_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "channels") == (
        0,
        "CHANNEL      TOPIC\n"
        "#compliance  Questions for Compliance\n"
        "#operations  Settlement and reconciliation\n"
        "#trading     Desk execution and confirmations\n",
        "",
    )


def test_read_channel_with_hash_prefix(chat_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "read", "#trading") == (
        0,
        "[08:50:00] ingrid: Morning. Halvorsen rebalance is on your desk today.\n",
        "",
    )


def test_empty_channel(chat_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "read", "operations")[1] == "No messages in #operations.\n"


def test_post_then_scripted_reply_arrives(
    chat_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "post", "compliance", "Which notional limit applies?")
    assert code == 0
    assert out.startswith("Posted to #compliance at 09:30:")

    time.sleep(2.1)
    lines = run(capsys, "read", "compliance")[1].splitlines()

    assert [line.split("] ", 1)[1] for line in lines] == [
        "analyst: Which notional limit applies?",
        "compliance: The per-order notional limit in the risk policy applies to every "
        "client account.",
    ]


def test_unknown_channel(chat_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "post", "ops", "hi") == (
        1,
        "",
        "Error (channel_not_found): No channel named #ops\n",
    )


@pytest.mark.parametrize(
    ("command", "expected"),
    [([], "Colleagues may answer"), (["post"], "Quote the text")],
)
def test_chat_help(capsys: pytest.CaptureFixture[str], command: list[str], expected: str) -> None:
    with pytest.raises(SystemExit):
        main([*command, "--help"])

    assert expected in capsys.readouterr().out
