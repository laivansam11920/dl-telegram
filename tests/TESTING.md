# Test Strategy and Execution Guide

This test suite is designed for `dl-telegram`, a Python package that exposes a CLI, a Telegram polling bot, scraping collectors, image/PDF exporters, and a small Flask health endpoint used by the Render deployment path.

The suite uses **pytest**. It is designed to run against the installed package or the project source tree. Unit and integration tests replace network calls, Telegram API calls, browser launches, and long-running loops with deterministic test doubles. No real Telegram token, external website, or Render service is required.

## 1. Test goals

The suite checks the following quality attributes:

- **Functional correctness:** parsing, filtering, downloading, PDF ordering, Telegram payload construction, polling offsets, CLI parsing, and health-check response.
- **Reliability:** cleanup on success and failure, exception propagation, retry behavior for polling request errors, and resource closure.
- **Security boundaries:** incoming Telegram updates are accepted only from the configured chat ID; tests never use real credentials.
- **Compatibility:** CLI command/options and the public contracts represented by the project's dataclasses.
- **Deployment behavior:** Render self-ping interval and Flask `/ping` route are exercised independently of a real Render deployment.
- **Regression detection:** a known `--fast` option defect is represented as an expected-failure test rather than being treated as a working feature.

## 2. Environment setup

Use the Python version required by the published package. The source currently uses the Python 3.12 `type` statement in `dl_bot/contracts/types.py`, so Python 3.12 or newer is required to import that source file.

### Install the package and test tools

```bash
python -m pip install --upgrade pip
python -m pip install dl-telegram
python -m pip install -r requirements-test.txt
```

The published package should provide its runtime dependencies. Flask is included in `requirements-test.txt` because it is used by the Render health endpoint and may be an optional deployment dependency in the package metadata.

### Running from a source checkout

Run commands from the repository root so that Python imports the checkout rather than a different installed copy. Install the project's runtime dependencies using the repository's own packaging/dependency instructions first, then install test tools:

```bash
python -m pip install -r requirements-test.txt
```

If the repository uses an editable-install workflow, install it before running tests:

```bash
python -m pip install -e .
```

The source bundle reviewed for this suite did not include `pyproject.toml`, `setup.py`, or the package's dependency metadata. Therefore, the editable-install command above is conditional on those files existing in the actual repository.

## 3. Run tests

Run the complete suite:

```bash
python -m pytest
```

Run only isolated unit tests:

```bash
python -m pytest -m unit
```

Run tests that exercise multiple components with external boundaries mocked:

```bash
python -m pytest -m integration
```

Run the Flask/Render optional tests:

```bash
python -m pytest -m optional
```

Run a single test module:

```bash
python -m pytest tests/test_telegram_poller.py -v
```

Run with coverage:

```bash
python -m pytest --cov=dl_bot --cov-report=term-missing --cov-report=html
```

The HTML report is written to `htmlcov/index.html`.

## 4. Test organization

| Test module | Main coverage |
|---|---|
| `test_contracts.py` | `CollectorOptions`, `ExportResult`, `InboundMessage` |
| `test_settings.py` | Environment aliases and default configuration values |
| `test_extension_filter.py` | Extension normalization, accepted/rejected URLs, query strings, ordering |
| `test_curl_cffi_collector.py` | Lazy image attributes, relative URLs, selector behavior, HTTP request arguments |
| `test_playwright_collector.py` | URL merging, network image tracking, browser lifecycle, navigation failures |
| `test_http_file_exporter.py` | Binary download, headers, status errors, result object, session ownership |
| `test_pdf_exporter.py` | Numeric ordering, extension filtering, PDF conversion boundary, cleanup |
| `test_telegram_exporter.py` | `sendMessage`, `sendDocument`, captions, API errors, session closing |
| `test_telegram_poller.py` | URL commands, offset persistence, chat filtering, retry and cleanup flow |
| `test_cli_config.py` | Parser, `.env` writing/updating, configuration command and dispatch |
| `test_download_jobs.py` | Collector fallback, scrape-job pipeline, credential validation, `--fast` known gap |
| `test_bot_lifecycle.py` | Bot credentials, polling startup, cleanup after polling errors |
| `test_cli_download.py` | CLI download orchestration, PDF delivery, cleanup flag, Telegram exporter lifecycle |
| `test_flask_render_helpers.py` | Flask health endpoint, Render self-ping, `wsgi.py` launcher, startup helper |
| `test_html_utils.py` | URL validation, proxy selection, HTML request behavior |

## 5. Known expected-failure regression tests

The following tests are marked `regression` and `xfail` intentionally until the underlying issues are fixed:

- `test_fast_flag_selects_html_collector_regression`: the current source parses `--fast` and enters an `if kwargs.get("fast", False): ...` block, but the block contains only an ellipsis. The function then continues to instantiate `PlaywrightDom` regardless of the flag. The test describes the expected behavior (using `CurlCffiDOM` when fast mode is enabled).
- `test_dl_closes_telegram_exporter_regression`: the CLI download function creates a `TelegramExporter` but does not close it in a `finally` block.
- `test_get_html_rejects_whitespace_only_url_regression`: `get_html()` checks an empty string but does not strip and reject a whitespace-only string before passing it to Requests.

Each test should become a normal passing regression test after its issue is corrected. The fast-mode test specifically describes the expected behavior (using `CurlCffiDOM` when fast mode is enabled). The current source parses `--fast` and enters an `if kwargs.get("fast", False): ...` block, but the block contains only an ellipsis. The function then continues to instantiate `PlaywrightDom` regardless of the flag. The test describes the expected behavior (using `CurlCffiDOM` when fast mode is enabled) and should become a normal passing test after that behavior is implemented.

A normal test run should report the marked tests as `XFAIL` while the known gaps remain. If one unexpectedly passes, pytest reports `XPASS`; review the implementation and remove the marker once the fix is confirmed.

## 6. External systems and test isolation

The suite does not:

- Call the live Telegram Bot API.
- Use real bot tokens or chat IDs.
- Launch a real Chromium browser or require `playwright install chromium`; Playwright launch/page behavior is exercised with fakes.
- Connect to a real website.
- Connect to a Render deployment.
- Keep a real polling loop running.

Instead, tests inject fake sessions, fake responses, browser/page doubles, and controlled exceptions. A test that requires Flask is marked `optional` and can be run separately.

## 7. Known implementation risks exposed by source review

These are observations from the reviewed source, not claims that the test suite has fixed them:

1. **`--fast` is currently a no-op.** The parser accepts the option, but `dl()` does not select `CurlCffiDOM` when it is true.
2. **`--env-file` is a `config` parser option.** Runtime settings are loaded by `load_dotenv(find_dotenv(), override=True)`, which does not automatically use an arbitrary path passed to the `config` command. A custom env file can therefore be written successfully but not necessarily loaded by a later `bot` or `get` invocation.
3. **The package's published command name and `argparse` program label are separate concerns.** The parser sets `prog="dl-telegram"`; the installed console-script name `dl-bot` is defined by package metadata, which was not included in the reviewed source bundle.
4. **The CLI `get` path sends the generated PDF to Telegram.** It is not a local-only download command. The output path controls where the PDF is generated, subject to cleanup behavior.
5. **`dl()` does not visibly close its `TelegramExporter` session.** A cleanup test should be added after resource ownership is corrected or the function is refactored to guarantee closure.
6. **The `wsgi.py` module is an executable launcher.** It starts background threads only under `if __name__ == "__main__"`; importing it does not expose a conventional module-level `app` object for a Gunicorn-style WSGI server.
7. **`my_daily_task()` is not a scheduler by itself.** It calls `dl_telegram()` once and catches errors. The reviewed `wsgi.py` starts the bot directly in a thread and does not invoke `my_daily_task()`.
8. **Image filtering is extension-based.** It checks the URL path suffix, not the actual response MIME type or image bytes.
9. **A failed image download is represented as an `ExportResult`, but the current job pipeline does not inspect that result.** A PDF can therefore be attempted even if some or all downloads failed; the exporter will raise when no numbered images exist.
10. **The Render self-ping loop waits 10 seconds before its first request and then waits 600 seconds between requests.** It only sends a request when `RENDER_EXTERNAL_URL` is non-empty.
11. **Whitespace-only URLs are not rejected by `get_html()`.** The function checks truthiness but does not strip the supplied value before passing it to Requests.

These should be converted into regular regression tests when the associated behavior is clarified and corrected. Avoid changing the expected results merely to make a test green; tests should reflect approved product behavior.

## 8. Recommended CI gate

A professional CI workflow should, at minimum:

1. Run on the supported Python versions (at least Python 3.12+ for the current source syntax).
2. Install the project and `requirements-test.txt` in a clean environment.
3. Run `python -m pytest`.
4. Publish a coverage report.
5. Fail on unexpected test failures; review `XFAIL`/`XPASS` changes explicitly.
6. Run package build and installation checks separately from unit tests.

A coverage percentage is not hard-coded here. Set a threshold only after the full repository and its testable/excluded modules are known; an arbitrary threshold can reward line execution without meaningful assertions.

## 9. Manual pre-release checklist

The following checks require a real test bot and a controlled staging environment, so they are intentionally not part of the automated suite:

- Confirm that the installed `dl-bot` command is registered by the package metadata.
- Configure a dedicated Telegram bot and verify that only the configured chat can trigger work.
- Test a static-image page, a JavaScript/lazy-loaded page, a page with no supported image URLs, and a page that blocks automated requests.
- Test a large page and a page with broken image URLs.
- Confirm the actual PDF can be opened and its pages follow numeric image order.
- Verify the bot's polling offset survives process restart.
- Deploy the Render start command in a staging service and verify `/ping`, background bot startup, restart behavior, and environment variables.
- Verify shutdown/restart behavior does not leave duplicate polling processes.

Do not use production bot credentials in test logs or CI output.
