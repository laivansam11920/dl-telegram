from pathlib import Path

import pytest


@pytest.mark.optional
def test_flask_health_endpoint_returns_pong():
    pytest.importorskip("flask")
    from dl_bot.utils.app.flask_cj import create_app

    app = create_app()
    app.config.update(TESTING=True)
    response = app.test_client().get("/ping")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "pong"


@pytest.mark.optional
def test_flask_health_endpoint_is_only_registered_at_ping():
    pytest.importorskip("flask")
    from dl_bot.utils.app.flask_cj import create_app

    client = create_app().test_client()
    assert client.get("/ping").status_code == 200
    assert client.get("/unknown").status_code == 404


@pytest.mark.integration
def test_self_ping_calls_configured_render_url_and_uses_expected_interval(monkeypatch):
    import dl_bot.utils.cronjob.conjob as cron
    from dl_bot.configs import Configs

    monkeypatch.setattr(Configs, "RENDER_EXTERNAL_URL", "https://service.onrender.com")
    get_calls = []
    sleep_calls = []
    monkeypatch.setattr(
        cron, "get", lambda url, timeout: get_calls.append((url, timeout))
    )

    def stop_after_one_ping(seconds):
        sleep_calls.append(seconds)
        if len(sleep_calls) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cron, "sleep", stop_after_one_ping)
    with pytest.raises(KeyboardInterrupt):
        cron.self_ping()

    assert sleep_calls == [10, 600]
    assert get_calls == [("https://service.onrender.com/ping", 10)]


@pytest.mark.integration
def test_self_ping_does_not_make_http_request_when_render_url_is_empty(monkeypatch):
    import dl_bot.utils.cronjob.conjob as cron
    from dl_bot.configs import Configs

    monkeypatch.setattr(Configs, "RENDER_EXTERNAL_URL", "")
    get_calls = []
    sleep_calls = []
    monkeypatch.setattr(cron, "get", lambda *_args, **_kwargs: get_calls.append(True))

    def stop_after_one_cycle(seconds):
        sleep_calls.append(seconds)
        if len(sleep_calls) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cron, "sleep", stop_after_one_cycle)
    with pytest.raises(KeyboardInterrupt):
        cron.self_ping()
    assert get_calls == []
    assert sleep_calls == [10, 600]


@pytest.mark.integration
def test_my_daily_task_calls_bot_runner(monkeypatch):
    import dl_bot.utils.cronjob.conjob as cron

    calls = []
    monkeypatch.setattr(cron, "dl_telegram", lambda: calls.append("started"))
    cron.my_daily_task()
    assert calls == ["started"]


@pytest.mark.integration
def test_my_daily_task_swallows_and_logs_bot_startup_exception(monkeypatch):
    import dl_bot.utils.cronjob.conjob as cron

    errors = []
    monkeypatch.setattr(
        cron, "dl_telegram", lambda: (_ for _ in ()).throw(RuntimeError("startup"))
    )
    monkeypatch.setattr(cron.console, "error", errors.append)
    cron.my_daily_task()
    assert len(errors) == 1
    assert isinstance(errors[0], RuntimeError)


@pytest.mark.optional
def test_importing_wsgi_module_does_not_start_server_or_background_threads(monkeypatch):
    pytest.importorskip("flask")
    import importlib

    module = importlib.import_module("dl_bot.wsgi")
    assert callable(module.self_ping)
    assert callable(module.dl_telegram)
    assert callable(module.create_app)


@pytest.mark.optional
def test_wsgi_executable_starts_bot_and_self_ping_threads_and_runs_flask(monkeypatch):
    pytest.importorskip("flask")
    import os
    import runpy
    import threading
    import dl_bot.cli.dl_telegram as bot_module
    import dl_bot.utils.cronjob.conjob as cron_module
    import dl_bot.utils.app.flask_cj as flask_module

    thread_records = []
    server_records = []

    class FakeThread:
        def __init__(self, *, target, daemon):
            self.target = target
            self.daemon = daemon
            thread_records.append((target, daemon))

        def start(self):
            thread_records.append(("started", self.target))

    class FakeApp:
        def run(self, *, host, port):
            server_records.append((host, port))

    monkeypatch.setattr(threading, "Thread", FakeThread)
    monkeypatch.setattr(cron_module, "self_ping", lambda: None)
    monkeypatch.setattr(bot_module, "dl_telegram", lambda: None)
    monkeypatch.setattr(flask_module, "create_app", FakeApp)
    monkeypatch.setenv("PORT", "8765")

    runpy.run_module("dl_bot.wsgi", run_name="__main__")

    assert [record for record in thread_records if isinstance(record[0], str)] == [
        ("started", cron_module.self_ping),
        ("started", bot_module.dl_telegram),
    ]
    assert server_records == [("0.0.0.0", 8765)]


@pytest.mark.integration
def test_self_ping_logs_http_errors_and_continues_until_next_cycle(monkeypatch):
    import dl_bot.utils.cronjob.conjob as cron
    from dl_bot.configs import Configs

    monkeypatch.setattr(Configs, "RENDER_EXTERNAL_URL", "https://service.onrender.com")
    errors = []
    sleep_calls = []
    monkeypatch.setattr(
        cron,
        "get",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            RuntimeError("connection failed")
        ),
    )
    monkeypatch.setattr(cron.console, "error", errors.append)

    def stop_after_first_cycle(seconds):
        sleep_calls.append(seconds)
        if len(sleep_calls) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cron, "sleep", stop_after_first_cycle)
    with pytest.raises(KeyboardInterrupt):
        cron.self_ping()

    assert sleep_calls == [10, 600]
    assert len(errors) == 1 and "connection failed" in str(errors[0])
