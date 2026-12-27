# Test Execution Record

This record describes the validation run performed while preparing this suite. It is not a guarantee about every operating system, dependency version, or deployment environment.

## Result

| Status | Count |
|---|---:|
| Passed | 116 |
| Skipped | 4 |
| Expected failures (`XFAIL`) | 3 |
| Unexpected failures | 0 |

The suite therefore completed with no unexpected failures in the validation environment.

## Validation environment and limits

- Python: 3.13.5.
- Source under test: files reconstructed from the user-provided Repomix source snapshot.
- No Telegram API, external website, Chromium browser, or Render service was contacted.
- The validation container did not have `curl_cffi` or `img2pdf` installed and had no package-index network access. Temporary import shims were used for these two third-party modules so the project modules could be imported. Their I/O operations are mocked in the relevant tests; this run does not validate the real third-party libraries.
- Flask was not installed, so four optional Flask/WSGI tests were skipped. Install `requirements-test.txt` in a normal test environment to run them.

## Expected failures

The three expected failures are intentional regression checks for issues present in the reviewed source:

1. `dl(..., fast=True)` does not currently select `CurlCffiDOM`; it still executes the Playwright collector path.
2. `cli.main.dl()` does not currently close the `TelegramExporter` session in a `finally` block.
3. `get_html("   ")` does not currently reject a whitespace-only URL before passing it to Requests.

These tests should be changed to ordinary passing tests after the relevant fixes are implemented and verified. Do not remove the assertions just to make the test summary green.

## Reproduce

From the repository root, after installing the project and test dependencies:

```bash
python -m pip install dl-telegram
python -m pip install -r requirements-test.txt
python -m pytest -v
```

When testing a source checkout rather than the published package, make sure Python resolves `dl_bot` from the checkout being tested. The supplied source snapshot did not include packaging metadata, so an editable install (`python -m pip install -e .`) is available only if the actual repository contains a supported build configuration.
