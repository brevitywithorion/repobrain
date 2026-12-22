"""Tests for home-relative workspace expansion in doctor, report, and log-decision commands."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from rb_cli.cli import app

runner = CliRunner()


def test_report_expands_home_and_preserves_existing_unicode_entries(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_cwd = tmp_path / "cwd"
    fake_home.mkdir(exist_ok=True)
    fake_cwd.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.chdir(fake_cwd)

    existing_file = fake_home / "demo" / ".repobrain" / "memory" / "reports.md"
    existing_file.parent.mkdir(parents=True)
    existing_file.write_text("# Existing\n\nPoprzedni wpis 中文\n", encoding="utf-8")

    result = runner.invoke(app, ["report", "Nowy raport zażółć", "--workspace", "~/demo"])
    assert result.exit_code == 0, result.output
    assert not (fake_cwd / "~").exists()
    content = existing_file.read_text(encoding="utf-8")
    assert "Poprzedni wpis 中文" in content
    assert "Nowy raport zażółć" in content

    # Relative path still resolves against cwd
    rel_result = runner.invoke(app, ["report", "Relative entry", "--workspace", "rel-proj"])
    assert rel_result.exit_code == 0, rel_result.output
    assert (fake_cwd / "rel-proj" / ".repobrain" / "memory" / "reports.md").exists()

    # Absolute path is preserved
    abs_dir = tmp_path / "abs-proj"
    abs_result = runner.invoke(app, ["report", "Absolute entry", "--workspace", str(abs_dir)])
    assert abs_result.exit_code == 0, abs_result.output
    assert (abs_dir / ".repobrain" / "memory" / "reports.md").exists()


def test_log_decision_expands_home_and_preserves_existing_unicode_entries(tmp_path: Path, monkeypatch) -> None:
    fake_home = tmp_path / "home"
    fake_cwd = tmp_path / "cwd"
    fake_home.mkdir(exist_ok=True)
    fake_cwd.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.chdir(fake_cwd)

    existing_file = fake_home / "demo" / ".repobrain" / "decisions" / "log.md"
    existing_file.parent.mkdir(parents=True)
    existing_file.write_text("# Decisions\n\nPoprzednia decyzja 中文\n", encoding="utf-8")

    result = runner.invoke(
        app,
        ["log-decision", "Use SQLite", "Prostszy deployment zażółć", "--workspace", "~/demo"],
    )
    assert result.exit_code == 0, result.output
    assert not (fake_cwd / "~").exists()
    content = existing_file.read_text(encoding="utf-8")
    assert "Poprzednia decyzja 中文" in content
    assert "**Decision:** Use SQLite" in content
    assert "**Rationale:** Prostszy deployment zażółć" in content


def test_doctor_expands_home_relative_and_preserves_relative_and_absolute(
    tmp_path: Path, monkeypatch
) -> None:
    from unittest.mock import patch

    fake_home = tmp_path / "home"
    fake_cwd = tmp_path / "cwd"
    home_ws = fake_home / "demo"
    rel_ws = fake_cwd / "rel-proj"
    abs_ws = tmp_path / "abs-proj"
    for d in (home_ws, rel_ws, abs_ws):
        d.mkdir(parents=True)

    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.chdir(fake_cwd)

    cases = [
        ("~/demo", home_ws.resolve()),
        ("rel-proj", rel_ws.resolve()),
        (str(abs_ws), abs_ws.resolve()),
    ]
    for workspace_arg, expected_path in cases:
        seen_env_paths: list[Path] = []
        seen_knowledge_paths: list[Path] = []
        seen_provider_calls: list[tuple[Path, bool]] = []

        def fake_load_env(path: Path):
            seen_env_paths.append(path)
            return True, {"RB_HOST_RUNNER": "codex"}, False

        def fake_knowledge(path: Path):
            seen_knowledge_paths.append(path)
            return "✓", "indexed (mock)"

        def fake_provider(path: Path, values, routes, *, enabled: bool):
            seen_provider_calls.append((path, enabled))
            return "✓", "offline (mock)"

        with (
            patch("rb_cli.cli._engine_is_available", return_value=(True, "ok")),
            patch("rb_cli.cli._load_workspace_env", side_effect=fake_load_env),
            patch("rb_cli.cli._knowledge_health", side_effect=fake_knowledge),
            patch("rb_cli.cli._check_provider", side_effect=fake_provider),
        ):
            result = runner.invoke(app, ["doctor", "--workspace", workspace_arg])

        assert result.exit_code == 0, result.output
        assert seen_env_paths == [expected_path]
        assert seen_knowledge_paths == [expected_path]
        assert seen_provider_calls == [(expected_path, False)]
        assert not (fake_cwd / "~").exists()
