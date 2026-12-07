from pathlib import Path

import pytest
from generator.__main__ import main
from generator.rebalance import RebalanceKnobs, render


def tree(directory: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def test_same_seed_gives_byte_identical_folders(tmp_path: Path) -> None:
    main(["rebalance", "--seed", "1", "--count", "20", "--out", str(tmp_path / "a")])
    main(["rebalance", "--seed", "1", "--count", "20", "--out", str(tmp_path / "b")])

    for index in range(1, 21):
        name = f"rebalance-{index:04d}"
        assert tree(tmp_path / "a" / name) == tree(tmp_path / "b" / name), name


def test_different_seeds_differ() -> None:
    first = render(1, RebalanceKnobs()).contents
    second = render(2, RebalanceKnobs()).contents

    assert first["environment/seed/exchange.json"] != second["environment/seed/exchange.json"]
    assert first["tests/admin_token"] != second["tests/admin_token"]


def test_existing_folder_needs_force(tmp_path: Path) -> None:
    main(["rebalance", "--seed", "3", "--out", str(tmp_path)])

    with pytest.raises(FileExistsError, match="--force"):
        main(["rebalance", "--seed", "3", "--out", str(tmp_path)])
    assert main(["rebalance", "--seed", "3", "--out", str(tmp_path), "--force"]) == 0


def test_force_refuses_to_replace_a_folder_that_is_not_a_task(tmp_path: Path) -> None:
    (tmp_path / "rebalance-0004").mkdir()
    (tmp_path / "rebalance-0004" / "notes.txt").write_text("keep me")

    with pytest.raises(FileExistsError, match="does not look like a task"):
        main(["rebalance", "--seed", "4", "--out", str(tmp_path), "--force"])
    assert (tmp_path / "rebalance-0004" / "notes.txt").read_text() == "keep me"
