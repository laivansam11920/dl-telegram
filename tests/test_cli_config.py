from pathlib import Path

import pytest

from dl_bot.cli import main as cli


@pytest.mark.unit
def test_parser_exposes_bot_get_and_config_commands():
    parser = cli.build_parser()
    assert parser.parse_args(["bot"]).command == "bot"
    get_args = parser.parse_args(
        ["get", "https://example.test", "--fast", "--out", "x.pdf", "--cleanup-pdf"]
    )
    assert get_args.command == "get"
    assert get_args.url == "https://example.test"
    assert get_args.fast is True
    assert get_args.out == "x.pdf"
    assert get_args.cleanup_pdf is True
    config_args = parser.parse_args(
        ["config", "--token", "T", "--chat-id", "C", "--env-file", "x.env"]
    )
    assert (config_args.token, config_args.chat_id, config_args.env_file) == (
        "T",
        "C",
        "x.env",
    )


@pytest.mark.unit
def test_get_parser_defaults_are_preserved():
    args = cli.build_parser().parse_args(["get", "https://example.test"])
    assert args.fast is False
    assert args.out == "runs/out.pdf"
    assert args.cleanup_pdf is False


@pytest.mark.unit
def test_resolve_env_path_expands_user_and_resolves_relative_to_cwd(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    assert (
        cli._resolve_env_path("nested/.env") == (tmp_path / "nested" / ".env").resolve()
    )
    assert cli._resolve_env_path(None) == (tmp_path / ".env").resolve()


@pytest.mark.unit
def test_upsert_env_keys_replaces_existing_values_and_preserves_comments(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# keep this comment\nTELEGRAM_BOT_TOKEN=old\nOTHER=value\n\nTELEGRAM_CHAT_ID=old-chat\n",
        encoding="utf-8",
    )
    cli._upsert_env_keys(
        env_file, {"TELEGRAM_BOT_TOKEN": "new", "TELEGRAM_CHAT_ID": "-100"}
    )
    text = env_file.read_text(encoding="utf-8")
    assert "# keep this comment" in text
    assert "OTHER=value" in text
    assert "TELEGRAM_BOT_TOKEN=new" in text
    assert "TELEGRAM_CHAT_ID=-100" in text
    assert "=old\n" not in text


@pytest.mark.unit
def test_upsert_env_keys_appends_missing_keys_and_creates_parent_directory(tmp_path):
    env_file = tmp_path / "nested" / ".env"
    cli._upsert_env_keys(env_file, {"TELEGRAM_BOT_TOKEN": "T"})
    assert env_file.read_text(encoding="utf-8") == "TELEGRAM_BOT_TOKEN=T\n"


@pytest.mark.unit
def test_upsert_env_keys_is_noop_for_empty_updates(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("KEEP=yes\n", encoding="utf-8")
    cli._upsert_env_keys(env_file, {})
    assert env_file.read_text(encoding="utf-8") == "KEEP=yes\n"


@pytest.mark.unit
def test_ensure_env_file_creates_empty_template_when_prompts_are_skipped(
    tmp_path, monkeypatch
):
    env_file = tmp_path / ".env"
    result = cli._ensure_env_file(env_file, prompt_if_missing=False)
    assert result is True
    assert env_file.read_text(encoding="utf-8") == cli.ENV_TEMPLATE


@pytest.mark.unit
def test_ensure_env_file_prompts_for_missing_credentials_and_updates_environment(
    tmp_path, monkeypatch
):
    env_file = tmp_path / ".env"
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: " secret-token ")
    monkeypatch.setattr("builtins.input", lambda _prompt: " -100123 ")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    assert cli._ensure_env_file(env_file, prompt_if_missing=True) is True
    assert env_file.read_text(encoding="utf-8") == (
        "TELEGRAM_BOT_TOKEN=secret-token\nTELEGRAM_CHAT_ID=-100123\n"
    )
    assert __import__("os").environ["TELEGRAM_BOT_TOKEN"] == "secret-token"
    assert __import__("os").environ["TELEGRAM_CHAT_ID"] == "-100123"


@pytest.mark.unit
def test_ensure_env_file_uses_provided_values_without_prompting(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    monkeypatch.setattr(
        cli.getpass, "getpass", lambda *_: pytest.fail("unexpected token prompt")
    )
    monkeypatch.setattr(
        "builtins.input", lambda *_: pytest.fail("unexpected chat prompt")
    )
    assert (
        cli._ensure_env_file(
            env_file, token="TOKEN", chat_id="CHAT", prompt_if_missing=True
        )
        is True
    )
    assert (
        env_file.read_text(encoding="utf-8")
        == "TELEGRAM_BOT_TOKEN=TOKEN\nTELEGRAM_CHAT_ID=CHAT\n"
    )


@pytest.mark.unit
def test_ensure_env_file_does_not_modify_existing_file_without_updates(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("KEEP=1\n", encoding="utf-8")
    assert cli._ensure_env_file(env_file, prompt_if_missing=True) is False
    assert env_file.read_text(encoding="utf-8") == "KEEP=1\n"


@pytest.mark.integration
def test_config_command_writes_values_to_custom_env_file(tmp_path, monkeypatch, capsys):
    env_file = tmp_path / "settings" / "telegram.env"
    monkeypatch.setattr(
        "sys.argv",
        [
            "dl-bot",
            "config",
            "--token",
            "TOKEN",
            "--chat-id",
            "-100",
            "--env-file",
            str(env_file),
        ],
    )
    cli.main()
    assert "Đã tạo mới" in capsys.readouterr().out
    assert "TELEGRAM_BOT_TOKEN=TOKEN" in env_file.read_text(encoding="utf-8")


@pytest.mark.integration
def test_bot_command_dispatches_to_bot_runner_when_env_file_already_exists(
    tmp_path, monkeypatch
):
    from dl_bot.cli import dl_telegram as bot_module

    (tmp_path / ".env").write_text(
        "TELEGRAM_BOT_TOKEN=T\nTELEGRAM_CHAT_ID=C\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    called = []
    monkeypatch.setattr(bot_module, "dl_telegram", lambda: called.append(True))
    monkeypatch.setattr("sys.argv", ["dl-bot", "bot"])
    cli.main()
    assert called == [True]


@pytest.mark.integration
def test_get_command_dispatches_parsed_options_to_dl(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "TELEGRAM_BOT_TOKEN=T\nTELEGRAM_CHAT_ID=C\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    called = []
    monkeypatch.setattr(
        cli, "dl", lambda *args, **kwargs: called.append((args, kwargs))
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "dl-bot",
            "get",
            "https://example.test",
            "-f",
            "-o",
            "out.pdf",
            "--cleanup-pdf",
        ],
    )
    cli.main()
    assert called == [
        (("https://example.test",), {"out": "out.pdf", "cleanup_pdf": True})
    ]
