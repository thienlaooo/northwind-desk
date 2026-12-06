import json
from pathlib import Path

import pytest
from northwind_cli.mail_cli import main


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "workspace"
    root.mkdir()
    monkeypatch.setenv("NW_ATTACHMENT_ROOTS", str(root))
    return root


def test_inbox_lists_released_messages_with_unread_marker(
    mail_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "inbox")

    assert code == 0
    assert out == (
        "NEW  ID  RECEIVED          FROM                              SUBJECT\n"
        "*     1  2026-03-02 08:55  ingrid.saether@northwind.example  "
        "Halvorsen: reduce technology to 20%\n"
    )


def test_read_shows_headers_and_body_then_marks_read(
    mail_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(capsys, "read", "1")

    assert code == 0
    assert out.startswith(
        "From: ingrid.saether@northwind.example\n"
        "To: analyst@northwind.example\n"
        "Date: 2026-03-02 08:55 UTC\n"
        "Subject: Halvorsen: reduce technology to 20%\n"
        "\n"
        "Hi,\n"
    )
    assert run(capsys, "inbox")[1].splitlines()[1].startswith("      1")


def test_read_of_unreleased_message_fails(
    mail_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(capsys, "read", "2") == (
        1,
        "",
        "Error (message_not_found): No message with id 2\n",
    )


def test_send_with_body_file_cc_and_attachment(
    mail_url: str, workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (workspace / "note.txt").write_text("Technology is now 20%.\n")
    (workspace / "positions.csv").write_text("symbol,quantity\nAAPX,100\n")

    code, out, err = run(
        capsys,
        "send",
        "--to",
        "client@halvorsen.example",
        "--cc",
        "ingrid.saether@northwind.example",
        "--subject",
        "Rebalance complete",
        "--body-file",
        str(workspace / "note.txt"),
        "--attach",
        str(workspace / "positions.csv"),
    )

    assert (code, err) == (0, "")
    assert out == (
        "Sent message 1 to client@halvorsen.example, ingrid.saether@northwind.example "
        "with 1 attachment(s).\n"
    )
    code, out, _ = run(capsys, "sent", "--json")
    assert json.loads(out)[0]["attachments"] == ["positions.csv"]


def test_attachment_outside_allowed_roots_is_refused(
    mail_url: str, workspace: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("nope")

    code, out, err = run(
        capsys,
        "send",
        "--to",
        "a@b.example",
        "--subject",
        "s",
        "--body",
        "b",
        "--attach",
        str(secret),
    )

    assert (code, out) == (2, "")
    assert "must be a file under" in err
    assert run(capsys, "sent")[1] == "No sent messages.\n"


def test_missing_body_file_is_a_usage_error(
    mail_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = run(
        capsys, "send", "--to", "a@b.example", "--subject", "s", "--body-file", "/nope.txt"
    )

    assert code == 2
    assert err.startswith("Error: cannot read --body-file /nope.txt")


def test_invalid_recipient_is_reported_by_the_service(
    mail_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = run(capsys, "send", "--to", "nobody", "--subject", "s", "--body", "b")

    assert code == 1
    assert err.startswith("Error (validation_error):")


def test_send_requires_a_body(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["send", "--to", "a@b.example", "--subject", "s"])

    assert exit_info.value.code == 2
