# dl-telegram

**A Python package with a command-line interface (CLI) and a Telegram bot for collecting images from a web page, downloading supported image files, converting them into a PDF, and delivering the PDF through Telegram.**

[PyPI](https://pypi.org/project/dl-telegram/) · [Source repository](https://github.com/laivansam11920/dl-telegram) · [English](#english-documentation) · [Tiếng Việt](#tài-liệu-tiếng-việt)

> **Installation model:** install the package from PyPI with `pip install dl-telegram`. You do not need to clone the repository or install the project dependencies one by one for normal CLI use. The package exposes the `dl-bot` command.

---

# English documentation

## Table of contents

- [Overview](#overview)
- [How the image-to-PDF pipeline works](#how-the-image-to-pdf-pipeline-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Setup method 1: interactive configuration](#setup-method-1-interactive-configuration)
- [Setup method 2: environment variables or a `.env` file](#setup-method-2-environment-variables-or-a-env-file)
- [CLI reference](#cli-reference)
- [Using the Telegram bot](#using-the-telegram-bot)
- [Deploying on Render](#deploying-on-render)
- [Configuration reference](#configuration-reference)
- [Files, output, and cleanup](#files-output-and-cleanup)
- [Troubleshooting](#troubleshooting)
- [Security and responsible use](#security-and-responsible-use)
- [Implementation notes and known limitations](#implementation-notes-and-known-limitations)
- [Project structure](#project-structure)
- [License and project information](#license-and-project-information)

## Overview

`dl-telegram` is distributed as a Python package on [PyPI](https://pypi.org/project/dl-telegram/). It can be used from a terminal without running a web server, or it can run as a Telegram polling bot. A Flask wrapper is also included for the Render deployment workflow.

The package provides three CLI subcommands:

| Command | Purpose |
|---|---|
| `dl-bot config` | Create or update the Telegram credentials used by the application. |
| `dl-bot get <url>` | Process one web page, create a PDF from the images it finds, and send the PDF to the configured Telegram chat. |
| `dl-bot bot` | Start a long-running Telegram polling process that accepts page URLs from the configured chat. |

There are two ways to run the Telegram poller:

- **`dl-bot bot`** starts the poller directly. It does not start Flask or the self-ping thread.
- **`python -m dl_bot.wsgi`** starts the same Telegram polling function in a background thread, and also starts the Flask `/ping` endpoint and the self-ping loop. This is the launcher intended for the project's Render web-service setup.

The package is not a full website archiver and does not guarantee that every image on every website can be collected. It primarily reads image URLs from HTML `<img>` elements and filters URLs by their filename extension before downloading them.

## How the image-to-PDF pipeline works

The normal processing flow is:

1. **Try the browser-based collector.** Playwright launches Chromium in headless mode, opens the page, scrolls it to trigger some lazy-loading behavior, and reads image URLs from the rendered DOM.
2. **Fall back to static HTML collection if the browser step raises an exception.** The fallback uses `curl_cffi` to fetch the page and Beautiful Soup to parse image tags. It does not execute the page's JavaScript.
3. **Filter the image URLs.** By default, the URL path must end in `.webp`, `.jpg`, `.jpeg`, `.png`, `.gif`, or `.avif`.
4. **Download accepted URLs.** The downloader uses `requests`, sends the source page as the `Referer`, and saves files in numbered order.
5. **Create a PDF.** `img2pdf` combines the numbered image files in numeric order.
6. **Deliver the PDF.** The Telegram exporter sends the PDF to the configured chat using the Telegram Bot API.

Duplicate URLs are removed by the collectors. Individual HTTP download failures are logged and skipped, so the PDF may still be generated from images that downloaded successfully. If no usable numbered image files remain, PDF export raises an error.

### Playwright browser installation is optional

The Python `playwright` package is installed as a project dependency when the package is installed normally. Installing the Chromium browser binary is a separate step.

You may install Chromium with:

```bash
python -m playwright install chromium
```

**You can skip this browser-install command.** If Chromium is unavailable when the application tries to launch it, the current collection flow catches that exception and attempts the `curl_cffi` + Beautiful Soup fallback instead. That fallback is useful for pages whose image URLs are present in the returned HTML, but it cannot render JavaScript-driven pages. A page that depends on client-side rendering may therefore yield fewer images or none at all.

This optional step refers to installing the browser binary, not removing the Python `playwright` dependency. The current source imports Playwright's Python API; a missing Python package can cause an import error before the fallback logic is reached. Installing `dl-telegram` through pip should install its declared dependencies.

## Requirements

- **Python 3.12 or newer.** The package metadata on PyPI currently declares `Requires-Python: >=3.12`.
- Internet access to the target website, image hosts, and Telegram Bot API.
- A Telegram bot token and a numeric Telegram chat ID for `config`, `get`, and `bot` features.
- Chromium is recommended for browser-based collection, but the separate `playwright install chromium` step is optional because a static HTML fallback is present.
- **Flask is needed only for `python -m dl_bot.wsgi`.** The PyPI dependency metadata checked for this README does not list Flask, so install it explicitly for the Render/WSGI launcher. It is not needed to use the ordinary `dl-bot` CLI commands.

## Installation

### 1. (Recommended) Create a virtual environment

A virtual environment keeps this package's dependencies separate from other Python projects.

**Linux / macOS:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell:**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Check that the active interpreter is Python 3.12 or newer:

```bash
python --version
```

### 2. Install from PyPI

```bash
python -m pip install --upgrade pip
python -m pip install dl-telegram
```

This installs the published package and its declared Python dependencies. You do not need to clone the source repository for normal package usage.

Confirm that the CLI is available:

```bash
dl-bot --help
```

If your terminal cannot find `dl-bot`, make sure the virtual environment is activated. You can also close and reopen the terminal after installation.

### 3. Optional: install Chromium for Playwright

```bash
python -m playwright install chromium
```

Skip this step if you are happy to let the application try the static HTML fallback when Chromium is unavailable. Some JavaScript-heavy websites may require the browser collector to expose their images.

### 4. Extra dependency for the Flask/Render launcher

Only when you plan to run `python -m dl_bot.wsgi`, install Flask too:

```bash
python -m pip install Flask
```

The normal `dl-bot config`, `dl-bot get`, and `dl-bot bot` commands do not need the Flask server.

## Setup method 1: interactive configuration

This method uses the package's built-in `config` command to prompt for Telegram credentials and write them to an environment file.

### Step 1: create a Telegram bot

1. Open [@BotFather](https://t.me/BotFather) in Telegram and follow Telegram's bot-creation flow.
2. Copy the bot token. Treat it like a password: anyone who obtains it may be able to control the bot.
3. Open the bot's private conversation and press **Start**. If you intend to use a group, add the bot to that group.
4. Obtain the numeric chat ID of the private conversation or group that should be allowed to send URLs to the bot. The application does not implement a `/start` or `/id` command. Telegram's Bot API `getUpdates` response can be used to inspect the chat ID after the bot receives an update. Do not share a request URL or screenshot that exposes your bot token.

**Important:** `TELEGRAM_CHAT_ID` is used for both access control and delivery. The poller accepts messages only from this configured chat ID, and the exporter sends generated PDFs to the same chat. There is no separate input-chat and output-chat setting in the supplied implementation.

### Step 2: run the configuration command

```bash
dl-bot config
```

When the target `.env` file does not exist, the command prompts for:

- `TELEGRAM_BOT_TOKEN` — entered through a hidden password prompt.
- `TELEGRAM_CHAT_ID` — entered as ordinary terminal input.

The command writes the values to `.env` in the current working directory.

You may also provide the values as command-line arguments:

```bash
dl-bot config --token "YOUR_BOT_TOKEN" --chat-id "YOUR_CHAT_ID"
```

For security, the interactive prompt is preferable for the token. Values passed as command-line arguments may be recorded in shell history or visible in process information.

A custom configuration-file path can be supplied to the `config` command:

```bash
dl-bot config --env-file ./config/.env
```

### Step 3: check the configuration file

The file should contain both settings:

```dotenv
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_numeric_chat_id
```

If you press Enter without entering a value, the command can still create an empty template. Fill in the missing values before starting the bot.

**Existing-file behavior:** if `.env` already exists and you run `dl-bot config` without `--token` or `--chat-id`, the current code does not prompt again; it leaves the existing file unchanged. Pass the option(s) you want to update or edit the file yourself.

> **Important note about `.env` discovery:** the supplied source writes the file relative to the current working directory, but loads settings through `find_dotenv()` from the installed settings module. Depending on where the package is installed and how it is launched, `find_dotenv()` may search from the package's location rather than the directory where `dl-bot config` wrote the file. The source also does not pass a custom `--env-file` path into the runtime settings loader. If the application reports missing credentials after configuration, use the environment-variable method in Setup method 2, or ensure the runtime can discover the `.env` file. This is a source-level configuration limitation, not a reason to put credentials in the code.

### Step 4: start the bot or process one URL

Start the long-running Telegram bot:

```bash
dl-bot bot
```

Or process a single page from the CLI:

```bash
dl-bot get "https://example.com/page-with-images"
```

Both commands require valid Telegram credentials at runtime. The `get` command also sends the generated PDF to the configured Telegram chat.

## Setup method 2: environment variables or a `.env` file

This method is useful when you want to manage configuration yourself, run the package in a deployment environment, or avoid relying on the `config` prompt.

### Option A: set environment variables directly

This is the most reliable approach for a pip-installed package because the values are provided directly to the running process.

**Linux / macOS (current terminal session):**

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_CHAT_ID="your_numeric_chat_id"
```

**Windows PowerShell (current terminal session):**

```powershell
$env:TELEGRAM_BOT_TOKEN = "your_bot_token"
$env:TELEGRAM_CHAT_ID = "your_numeric_chat_id"
```

Then run either command:

```bash
dl-bot bot
```

or:

```bash
dl-bot get "https://example.com/page-with-images"
```

These examples set variables only for the current terminal session. To make them persistent, configure them through your operating system's environment-variable settings or the environment-variable panel of your hosting provider.

### Option B: create a `.env` file

A `.env` file can be used when it is placed in a location that the application's `find_dotenv()` call can discover. A typical project-level file looks like this:

```dotenv
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_numeric_chat_id

# Optional: extension used when downloaded image bytes are saved (default: webp)
FORMAT=webp

# Optional: public URL used by the self-ping loop in dl_bot.wsgi
RENDER_EXTERNAL_URL=
```

Only `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are needed for Telegram commands. `FORMAT` defaults to `webp`. `RENDER_EXTERNAL_URL` is used by the WSGI self-ping helper when it is set.

Do not commit a real `.env` file to Git. Add it to `.gitignore` and keep credentials out of source code. Do not assume that `--env-file` passed to `dl-bot config` automatically makes that custom file the runtime settings file; the supplied settings module independently calls `find_dotenv()`.

### Option C: set variables in Render

For Render deployment, use the service's **Environment** settings to add:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Render provides `PORT` and `RENDER_EXTERNAL_URL` to web services automatically. The application reads `PORT` in `wsgi.py`; the self-ping helper reads `RENDER_EXTERNAL_URL`. See [Render's default environment variables](https://render.com/docs/environment-variables).

## CLI reference

The package exposes the `dl-bot` command after installation.

### General help

```bash
dl-bot --help
dl-bot config --help
dl-bot get --help
```

### `dl-bot config`

Create or update the credentials file:

```bash
dl-bot config
```

Supported options:

| Option | Purpose |
|---|---|
| `--token` | Supply a Telegram bot token. Prefer the hidden interactive prompt when possible. |
| `--chat-id` | Supply the Telegram chat ID. |
| `--env-file` | Select the file that the `config` command reads or writes; defaults to `.env`. This path is not automatically forwarded to the runtime settings loader in the supplied source. |

Example:

```bash
dl-bot config --token "YOUR_BOT_TOKEN" --chat-id "YOUR_CHAT_ID" --env-file .env
```

### `dl-bot bot`

Start Telegram long polling:

```bash
dl-bot bot
```

The process remains active and waits for messages. Stop it with `Ctrl+C` when running in a terminal. This command starts the Telegram polling logic directly; it does not start Flask or the Render self-ping loop.

### `dl-bot get <url>`

Process one page and send the generated PDF to Telegram:

```bash
dl-bot get "https://example.com/page-with-images"
```

Options:

| Option | Purpose |
|---|---|
| `-o`, `--out` | Choose the local PDF output path. Default: `runs/out.pdf`. |
| `--cleanup-pdf` | Delete the selected PDF after the Telegram send attempt. |
| `-f`, `--fast` | Present in the CLI parser, but the supplied source contains only a placeholder for the `fast` branch and does not pass the parsed flag into the processing function. It currently does not switch to the static HTML collector. |

Choose a different output path:

```bash
dl-bot get "https://example.com/page-with-images" --out "output/example.pdf"
```

Delete the local PDF after sending:

```bash
dl-bot get "https://example.com/page-with-images" --out "runs/example.pdf" --cleanup-pdf
```

**Important:** `get` is not a local-only PDF converter. The current implementation checks for Telegram credentials and attempts to send the PDF to the configured Telegram chat. The selected PDF is kept locally unless `--cleanup-pdf` is used or its containing temporary directory is otherwise removed.

## Using the Telegram bot

Start the polling process:

```bash
dl-bot bot
```

From the chat whose ID matches `TELEGRAM_CHAT_ID`, send either a plain URL:

```text
https://example.com/page-with-images
```

or the `/get` form:

```text
/get https://example.com/page-with-images
```

The bot accepts only messages from the configured chat ID. For a valid URL it sends a processing message, collects and downloads supported images, creates a PDF, and sends the PDF back to that same chat. Unsupported text receives a message asking for an HTTP(S) URL or `/get <url>`.

The poller uses Telegram's `getUpdates` long-polling API with a default poll timeout of 25 seconds. It stores the last update offset in `runs/.telegram_offset` so already processed updates are not normally processed again after a restart.

### Operational notes

- Keep one polling instance per bot token unless you have deliberately designed coordination between instances. The supplied code does not provide multi-worker coordination for polling offsets.
- The process must remain online to receive messages. Stopping the process stops polling.
- The same configured chat ID controls which chat can submit URLs and where PDF files are delivered.
- The bot does not provide built-in commands to check status, change settings, list previous jobs, or select another output chat.

## Deploying on Render

The project includes `dl_bot/wsgi.py` to run the Telegram bot alongside a small Flask web application. This is different from running `dl-bot bot` directly.

### What `wsgi.py` starts

When launched with:

```bash
python -m dl_bot.wsgi
```

it starts the following components in one Python process:

1. A background thread running `dl_telegram()`, the same Telegram polling function used by `dl-bot bot`.
2. A background thread running the self-ping loop from `dl_bot/utils/cronjob/conjob.py`.
3. A Flask server listening on `0.0.0.0` at the port from the `PORT` environment variable, or `2011` if `PORT` is not set.

The Flask application exposes:

```text
GET /ping  ->  pong
```

The self-ping loop waits 10 seconds after startup. If `RENDER_EXTERNAL_URL` is set, it sends a request to `<RENDER_EXTERNAL_URL>/ping` and repeats that request every 10 minutes.

### Render service configuration

Create a **Web Service** in Render and connect the repository or source that contains the installed package launcher. Use the following settings:

| Render setting | Value |
|---|---|
| Runtime | Python 3.12 or newer |
| Build Command | `pip install dl-telegram Flask` |
| Start Command | `python -m dl_bot.wsgi` |
| Health Check Path (optional) | `/ping` |

The extra `Flask` installation is required because the WSGI module imports Flask, while Flask is not listed in the PyPI dependency metadata checked for this README. The package install pulls in the declared dependencies; the additional package supplies the web framework used by `wsgi.py`.

Add these secrets in Render's Environment settings:

```text
TELEGRAM_BOT_TOKEN = your_bot_token
TELEGRAM_CHAT_ID    = your_numeric_chat_id
```

Render automatically provides `PORT` and `RENDER_EXTERNAL_URL` for a web service. `wsgi.py` binds to `0.0.0.0` and reads `PORT`, while the self-ping helper reads `RENDER_EXTERNAL_URL`. Do not hard-code the bot token in the repository. See the official [Render Web Services guide](https://render.com/docs/web-services) and [Render environment-variable reference](https://render.com/docs/environment-variables).

### How `dl-bot bot` differs from `wsgi.py`

| Entry point | Telegram polling | Flask `/ping` | Self-ping loop |
|---|---:|---:|---:|
| `dl-bot bot` | Yes | No | No |
| `python -m dl_bot.wsgi` | Yes, in a background thread | Yes | Yes |

Both entry points use the same `dl_telegram()` function. The WSGI launcher does not implement a second, independent bot workflow; it wraps that same poller with Flask and the self-ping helper so the process can also expose an HTTP endpoint on Render.

### Important deployment caveats

- The folder is named `cronjob`, but the provided `wsgi.py` does not register a separate Render Cron Job or a scheduler. The active loop is the self-ping helper, which makes periodic HTTP requests. The `my_daily_task()` function in `conjob.py` is defined but is not called by `wsgi.py` in the supplied source.
- A self-ping loop is not a guarantee of uninterrupted uptime. The hosting platform may restart or stop a service according to its own lifecycle and plan rules.
- The supplied `wsgi.py` calls Flask's built-in `app.run()`. It is a convenient launcher implemented by this project, but it is not a Gunicorn-based production WSGI setup. Render's Flask guide recommends using a production WSGI server such as Gunicorn for production deployments. Do not replace the Start Command with `gunicorn ...` without first adapting the application to expose an importable Flask application and separating the background bot worker appropriately. See [Render's Flask deployment guide](https://render.com/docs/deploy-flask).
- A single process runs both the Telegram polling thread and the HTTP server. Do not scale this service to multiple instances without accounting for duplicate polling and update-offset coordination.

## Configuration reference

The source defines the following settings:

| Variable | Required? | Default | Description |
|---|---:|---|---|
| `TELEGRAM_BOT_TOKEN` | Yes for Telegram features | Empty | Authenticates requests to the Telegram Bot API. |
| `TELEGRAM_CHAT_ID` | Yes for Telegram features | Empty | The only chat accepted by the poller and the destination for messages/PDF documents. |
| `FORMAT` | No | `webp` | File extension used when downloaded image bytes are saved. |
| `DEFAULT_IMAGE_EXTS` | No | `.webp`, `.jpg`, `.jpeg`, `.png`, `.gif`, `.avif` | Allowed URL suffixes used by the image filter and recognized image suffixes used by PDF export. |
| `RENDER_EXTERNAL_URL` | No | Empty | Base URL used by the self-ping loop to request `/ping`. Render provides this variable for web services. |
| `PORT` | No | `2011` in the code | Port used by `wsgi.py`; Render supplies its own `PORT` value. |
| `OUT_PATH` | No | `imgs` | Declared in settings, but not used by the supplied CLI or bot processing flow. |

`DEFAULT_IMAGE_EXTS` is a tuple setting. If overriding it through environment variables, use a format supported by Pydantic Settings for complex values; a simple comma-separated string is not guaranteed to be parsed as intended.

## Files, output, and cleanup

Paths are relative to the process's current working directory unless an absolute path is supplied.

| Item | Location / behavior |
|---|---|
| CLI PDF | `runs/out.pdf` by default; can be changed with `--out`. |
| CLI temporary images | Stored under a UUID-named directory inside `runs/`, then removed during cleanup. |
| Telegram bot PDF | Created as `runs/<update_id>/out.pdf`, sent to Telegram, then the update directory is removed. |
| Telegram polling offset | `runs/.telegram_offset`. |
| Application log | `dl_bot/logs/app.log` relative to the installed package's source location; the logger rotates the file at 5 MB and keeps two backups. |

The PDF exporter removes its image input directory after creating the PDF, including when export raises an exception. The CLI removes its temporary working directory. In Telegram bot mode, the poller removes the per-update directory after processing. Keep a copy of the PDF before cleanup if you need a persistent artifact.

## Troubleshooting

### `Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID`

The process did not receive one or both required values. Check spelling and make sure the variables are set in the environment of the process that runs `dl-bot`. If you used `dl-bot config`, remember that the supplied source calls `find_dotenv()` independently during runtime; it may not discover a `.env` file written in the current directory after package installation. Try Setup method 2 and set the variables directly in the shell or hosting provider.

### `dl-bot` is not recognized

Make sure the virtual environment is activated and that `pip install dl-telegram` completed successfully. Check the interpreter and pip pair with:

```bash
python --version
python -m pip show dl-telegram
```

If necessary, close and reopen the terminal so its executable search path is refreshed.

### The `config` command did not prompt for credentials

The current implementation prompts only when the target env file does not exist. If it already exists, pass `--token` and/or `--chat-id` to update values, or edit the file manually. For runtime use, prefer direct environment variables if the installed settings loader does not discover the file.

### Chromium cannot be launched

You can install the browser binary with:

```bash
python -m playwright install chromium
```

However, this step is optional. If the browser launch fails, the current source tries the static HTML fallback. If there is an import error for the Python `playwright` module itself, reinstall the package and its dependencies:

```bash
python -m pip install --upgrade dl-telegram
```

### The bot does not respond

Confirm that `dl-bot bot` or the Render service is still running, the token is correct, and the message comes from the exact chat ID configured in `TELEGRAM_CHAT_ID`. The poller ignores messages from other chat IDs. Also make sure the bot has been started in the private chat or added to the intended group.

### No PDF is produced or no numbered images are found

Possible causes include:

- The page contains no image tags that the collector can read.
- The page relies on JavaScript that was not rendered because Chromium is unavailable.
- The static HTML fallback cannot see the page's dynamically inserted image URLs.
- Image URLs do not end with one of the accepted suffixes.
- Downloads failed, or the page serves images through CSS backgrounds, extensionless endpoints, or another mechanism this implementation does not collect.

Review terminal output and `dl_bot/logs/app.log` for collection and download errors.

### Some images are missing

The filter checks the URL path suffix, not the response's actual content type. A valid image endpoint without a recognized suffix can be rejected. Also, the browser collector's network-response tracker is not appended by default; normal collection uses image URLs found in the DOM.

### The local PDF disappeared

Check whether you supplied `--cleanup-pdf`. In bot mode, the per-update working directory is removed after the PDF is sent. In CLI mode, temporary image files and the working directory are cleaned up; the PDF normally remains at the selected `--out` path unless cleanup removes it or the output path is inside a directory that gets removed.

## Security and responsible use

- Keep the Telegram bot token private. Never publish it in a README, issue, screenshot, shell transcript, or source file.
- Do not commit a `.env` file containing real credentials. Use environment variables or a secrets manager for deployments.
- Use the tool only on pages and images you are authorized to access and download.
- Respect copyright, website terms, access restrictions, and applicable laws. A publicly reachable URL does not automatically grant permission to reproduce or redistribute its images.
- Avoid sending sensitive URLs or confidential page content to a Telegram chat that other people can access.

## Implementation notes and known limitations

The following points were checked against the supplied source snapshot and the current PyPI project metadata available when this README was prepared. Where source code and package metadata describe different layers, the distinction is called out.

| Area | Finding | Practical consequence |
|---|---|---|
| Python version | PyPI metadata declares Python `>=3.12`; the supplied source also uses the Python 3.12 `type` statement. | Use Python 3.12 or newer. |
| Installation | The package is distributed on PyPI and exposes the `dl-bot` CLI described by the project. | Install with `pip install dl-telegram`; do not need to clone the repository for normal use. |
| Optional browser binary | The collector catches an exception from Playwright collection and calls `CurlCffiDOM`. | Installing Chromium with `playwright install chromium` is optional, but JavaScript-heavy pages may need it. |
| Missing Playwright Python module | The supplied CLI imports `PlaywrightDom` before entering the browser-collection `try` block. | The fallback covers browser-launch/collection exceptions, not necessarily a missing Python dependency. Keep package dependencies installed. |
| `get` behavior | The supplied `dl()` checks Telegram credentials and calls `TelegramExporter.send_document()`. | `dl-bot get` sends the PDF to Telegram; it is not a local-only converter. |
| Chat access and delivery | The same `TELEGRAM_CHAT_ID` is passed to the poller and the exporter. | The configured chat is both the allowed input chat and the output destination. |
| `--fast` | The supplied CLI parses the flag, but does not pass it through to `dl()`; the `fast` branch is only a placeholder. | In the supplied source snapshot, `--fast` does not switch collectors. |
| Flask dependency | The current PyPI dependency metadata checked for this README does not list Flask, while `dl_bot.wsgi` imports it. | Install Flask separately when using the WSGI/Render launcher. |
| `.env` loading | `config` writes to a selected path, while runtime settings call `find_dotenv()` independently. | A custom `--env-file` is not automatically the runtime file; current-directory discovery after pip installation may also need verification. Direct environment variables avoid this ambiguity. |
| Render worker arrangement | `wsgi.py` starts `dl_telegram`, `self_ping`, and Flask in one process. | This is a combined web-service and bot launcher, not a separate scheduled Cron Job. |
| Cron helper | `my_daily_task()` exists in `conjob.py` but is not called from the supplied `wsgi.py`. | Do not describe it as an active scheduled task in this source snapshot. |
| Flask server | `wsgi.py` calls Flask's built-in `app.run()`. | This is not a Gunicorn production WSGI server configuration. |
| Network image collection | The Playwright collector has a network response tracker, but `include_network_tail` defaults to `False`. | Do not promise that every image response observed by the browser will be included. |
| URL filtering | `ImageExtensionFilter` checks the URL path suffix. | Extensionless image URLs and URLs with unrecognized extensions may be rejected even if the response contains image data. |
| `OUT_PATH` | The setting is declared but is not used in the supplied CLI or bot flow. | Do not rely on it to change the output directory. |

### Code improvements worth considering

These are review findings, not features implemented by this README:

1. **Make `.env` loading deterministic.** Align the `config` command's write path with the runtime settings loader; for example, explicitly load the current-working-directory `.env` or pass a configured env-file path through to settings.
2. **Implement or remove `--fast`.** The current parser advertises an option that does not change the collector in the supplied source.
3. **Declare Flask as an optional dependency or document it as an extra.** The Render launcher imports Flask, but the inspected PyPI dependency metadata does not declare it.
4. **Separate web serving and bot-worker concerns for production.** The current WSGI module starts Flask's built-in server and a long-running polling thread together. A production deployment should use a production WSGI server and a clearly managed worker process.
5. **Add tests and deployment checks.** Tests for environment loading, browser fallback, image filtering, cleanup, Telegram polling, and multiple-instance behavior would help prevent regressions.

No claim is made here that the live Telegram service, every target website, or a Render deployment was integration-tested. Runtime behavior should be checked against the exact PyPI release being deployed, especially when it differs from the supplied source snapshot.

## Project structure

The supplied source snapshot is organized as follows:

```text
dl-telegram/
└── dl_bot/
    ├── cli/
    │   ├── main.py                 # CLI commands and credential-file setup
    │   └── dl_telegram.py          # Telegram poller setup and scrape job
    ├── configs/
    │   └── settings.py             # Environment-backed settings
    ├── contracts/
    │   ├── schemas.py              # Collector options and data structures
    │   └── types.py                # HTML and JavaScript type aliases
    ├── plugins/
    │   ├── collectors/
    │   │   ├── playwright_dom.py   # Browser-based DOM collector
    │   │   └── curl_cffi_dom.py    # Static HTML fallback collector
    │   ├── exporters/
    │   │   ├── http_file.py        # Image downloader
    │   │   ├── pdf.py              # PDF generation
    │   │   └── telegram.py         # Telegram message/document delivery
    │   └── filters/
    │       └── ext_filter.py       # Image URL extension filter
    ├── triggers/
    │   └── telegram_poll.py        # Telegram long polling and URL handling
    ├── utils/
    │   ├── app/                    # Flask endpoint and logger
    │   ├── cronjob/                # Self-ping helper
    │   └── html/                   # HTML utility
    └── wsgi.py                     # Flask + bot + self-ping launcher
```

## License and project information

- **Project:** `dl-telegram`
- **Package index:** [PyPI – dl-telegram](https://pypi.org/project/dl-telegram/)
- **Repository:** <https://github.com/laivansam11920/dl-telegram>
- **License in the supplied source metadata:** MIT
- **Author in the supplied source metadata:** Lai Van Sam

---

# Tài liệu tiếng Việt

## Mục lục

- [Tổng quan](#tổng-quan)
- [Quy trình thu thập ảnh và tạo PDF](#quy-trình-thu-thập-ảnh-và-tạo-pdf)
- [Yêu cầu](#yêu-cầu)
- [Cài đặt](#cài-đặt)
- [Cách setup 1: cấu hình tương tác](#cách-setup-1-cấu-hình-tương-tác)
- [Cách setup 2: biến môi trường hoặc file `.env`](#cách-setup-2-biến-môi-trường-hoặc-file-env)
- [Hướng dẫn CLI](#hướng-dẫn-cli)
- [Sử dụng Telegram bot](#sử-dụng-telegram-bot)
- [Triển khai trên Render](#triển-khai-trên-render)
- [Tham chiếu cấu hình](#tham-chiếu-cấu-hình)
- [File đầu ra và dọn dẹp](#file-đầu-ra-và-dọn-dẹp)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Bảo mật và sử dụng có trách nhiệm](#bảo-mật-và-sử-dụng-có-trách-nhiệm)
- [Ghi chú triển khai và giới hạn đã biết](#ghi-chú-triển-khai-và-giới-hạn-đã-biết)
- [Cấu trúc dự án](#cấu-trúc-dự-án)
- [Giấy phép và thông tin dự án](#giấy-phép-và-thông-tin-dự-án)

## Tổng quan

`dl-telegram` là một package Python được phát hành trên [PyPI](https://pypi.org/project/dl-telegram/). Package có thể chạy trực tiếp từ terminal thông qua CLI mà không cần khởi động web server, hoặc chạy như một Telegram bot polling. Dự án cũng có Flask wrapper phục vụ cách triển khai trên Render.

Package cung cấp ba subcommand:

| Lệnh | Chức năng |
|---|---|
| `dl-bot config` | Tạo hoặc cập nhật thông tin xác thực Telegram mà ứng dụng sử dụng. |
| `dl-bot get <url>` | Xử lý một trang web, tạo PDF từ các ảnh tìm được và gửi PDF đến Telegram chat đã cấu hình. |
| `dl-bot bot` | Khởi chạy tiến trình Telegram polling liên tục, nhận URL từ chat đã cấu hình. |

Có hai cách khởi chạy Telegram poller:

- **`dl-bot bot`** chạy poller trực tiếp. Lệnh này không khởi động Flask hoặc self-ping thread.
- **`python -m dl_bot.wsgi`** chạy cùng hàm polling trong một background thread, đồng thời khởi động Flask `/ping` và vòng lặp self-ping. Đây là launcher dùng cho cấu hình Render của dự án.

Package không phải công cụ sao lưu toàn bộ website và không bảo đảm thu thập được mọi ảnh trên mọi trang web. Logic hiện tại chủ yếu đọc URL ảnh từ thẻ HTML `<img>`, sau đó lọc URL theo phần mở rộng trước khi tải xuống.

## Quy trình thu thập ảnh và tạo PDF

Quy trình xử lý thông thường gồm:

1. **Thử collector dùng trình duyệt.** Playwright khởi chạy Chromium ở chế độ headless, mở trang, cuộn trang để kích hoạt một số cơ chế lazy-loading và lấy URL ảnh từ DOM đã render.
2. **Chuyển sang collector HTML tĩnh nếu bước trình duyệt phát sinh exception.** Fallback dùng `curl_cffi` để tải HTML và Beautiful Soup để phân tích thẻ ảnh. Fallback không thực thi JavaScript của trang.
3. **Lọc URL ảnh.** Mặc định, đường dẫn URL phải kết thúc bằng `.webp`, `.jpg`, `.jpeg`, `.png`, `.gif` hoặc `.avif`.
4. **Tải URL hợp lệ.** Downloader sử dụng `requests`, gửi URL trang nguồn trong header `Referer` và lưu file theo thứ tự được đánh số.
5. **Tạo PDF.** `img2pdf` ghép các file ảnh theo thứ tự số.
6. **Gửi PDF.** Telegram exporter gửi PDF đến chat đã cấu hình thông qua Telegram Bot API.

Các collector loại bỏ URL trùng nhau. Lỗi HTTP khi tải từng ảnh được ghi log và bỏ qua, vì vậy PDF vẫn có thể được tạo từ những ảnh tải thành công. Nếu không còn file ảnh được đánh số hợp lệ, quá trình xuất PDF sẽ báo lỗi.

### Cài Chromium cho Playwright là tùy chọn

Thư viện Python `playwright` được cài như một dependency của package khi cài package bình thường. Tuy nhiên, browser binary Chromium là thành phần riêng.

Có thể cài Chromium bằng lệnh:

```bash
python -m playwright install chromium
```

**Bạn có thể bỏ qua lệnh cài browser này.** Nếu Chromium không khả dụng khi ứng dụng khởi chạy trình duyệt, luồng xử lý hiện tại sẽ bắt exception và thử fallback bằng `curl_cffi` + Beautiful Soup. Fallback phù hợp với trang có URL ảnh nằm sẵn trong HTML trả về, nhưng không render JavaScript. Vì vậy, trang phụ thuộc vào nội dung được JavaScript thêm vào có thể thu được ít ảnh hơn hoặc không thu được ảnh nào.

Bước tùy chọn này là cài browser binary, không phải gỡ bỏ thư viện Python `playwright`. Source hiện tại import API Python của Playwright; nếu thiếu hẳn package Python thì có thể phát sinh import error trước khi fallback được gọi. Cài `dl-telegram` bằng pip sẽ cài các dependency đã khai báo của package.

## Yêu cầu

- **Python 3.12 trở lên.** Metadata hiện tại trên PyPI khai báo `Requires-Python: >=3.12`.
- Kết nối Internet đến website mục tiêu, máy chủ lưu ảnh và Telegram Bot API.
- Telegram bot token và numeric chat ID để dùng `config`, `get` và `bot`.
- Khuyến nghị có Chromium để thu thập bằng trình duyệt, nhưng bước cài riêng bằng `playwright install chromium` là tùy chọn vì đã có fallback HTML tĩnh.
- **Chỉ cần Flask khi chạy `python -m dl_bot.wsgi`.** Metadata dependency trên PyPI được kiểm tra khi viết README này chưa liệt kê Flask, nên cần cài riêng Flask khi dùng Render/WSGI. Các lệnh CLI `dl-bot` thông thường không cần Flask server.

## Cài đặt

### 1. (Khuyến nghị) Tạo môi trường ảo

Môi trường ảo giúp tách dependency của package khỏi các dự án Python khác.

**Linux / macOS:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell:**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Kiểm tra phiên bản Python:

```bash
python --version
```

Phiên bản cần là Python 3.12 trở lên.

### 2. Cài package từ PyPI

```bash
python -m pip install --upgrade pip
python -m pip install dl-telegram
```

Lệnh này cài package đã phát hành cùng các dependency Python được khai báo. Khi sử dụng package thông thường, bạn không cần clone repository.

Kiểm tra CLI đã sẵn sàng:

```bash
dl-bot --help
```

Nếu terminal báo không tìm thấy `dl-bot`, hãy kiểm tra môi trường ảo đã được kích hoạt và package đã cài thành công. Có thể cần đóng rồi mở lại terminal sau khi cài.

### 3. Tùy chọn: cài Chromium cho Playwright

```bash
python -m playwright install chromium
```

Có thể bỏ qua bước này nếu chấp nhận để ứng dụng tự thử fallback HTML tĩnh khi Chromium không khả dụng. Một số website phụ thuộc nhiều vào JavaScript có thể cần browser collector để lấy được ảnh.

### 4. Cài thêm dependency cho Flask/Render launcher

Chỉ khi muốn chạy `python -m dl_bot.wsgi`, hãy cài thêm Flask:

```bash
python -m pip install Flask
```

Các lệnh CLI thông thường `dl-bot config`, `dl-bot get` và `dl-bot bot` không cần Flask server.

## Cách setup 1: cấu hình tương tác

Cách này dùng lệnh `config` tích hợp để hỏi thông tin Telegram và ghi chúng vào file môi trường.

### Bước 1: tạo Telegram bot

1. Mở [@BotFather](https://t.me/BotFather) trên Telegram và thực hiện quy trình tạo bot.
2. Sao chép bot token. Hãy bảo mật token như mật khẩu vì người có token có thể điều khiển bot.
3. Mở chat riêng với bot và nhấn **Start**. Nếu muốn dùng trong group, hãy thêm bot vào group đó.
4. Lấy numeric chat ID của chat riêng hoặc group được phép gửi URL cho bot. Ứng dụng không có command `/start` hoặc `/id`. Có thể kiểm tra phản hồi `getUpdates` của Telegram Bot API sau khi bot nhận được một update để tìm chat ID. Không chia sẻ request URL hoặc ảnh chụp màn hình làm lộ bot token.

**Lưu ý quan trọng:** `TELEGRAM_CHAT_ID` vừa dùng để kiểm soát quyền truy cập, vừa là nơi nhận PDF. Poller chỉ chấp nhận tin nhắn từ chat ID đã cấu hình và exporter gửi PDF về cùng chat đó. Implementation được cung cấp không có cấu hình chat đầu vào và chat đầu ra riêng biệt.

### Bước 2: chạy lệnh cấu hình

```bash
dl-bot config
```

Khi file `.env` đích chưa tồn tại, chương trình sẽ hỏi:

- `TELEGRAM_BOT_TOKEN` — nhập qua prompt ẩn, ký tự không hiển thị trên terminal.
- `TELEGRAM_CHAT_ID` — nhập như input thông thường.

Lệnh ghi các giá trị vào file `.env` trong thư mục làm việc hiện tại.

Bạn cũng có thể truyền giá trị qua tham số dòng lệnh:

```bash
dl-bot config --token "YOUR_BOT_TOKEN" --chat-id "YOUR_CHAT_ID"
```

Về bảo mật, nên dùng prompt tương tác để nhập token. Giá trị truyền qua tham số dòng lệnh có thể bị lưu trong shell history hoặc hiển thị trong thông tin tiến trình.

Có thể chỉ định đường dẫn file cấu hình riêng cho lệnh `config`:

```bash
dl-bot config --env-file ./config/.env
```

### Bước 3: kiểm tra file cấu hình

File cần có hai biến:

```dotenv
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_numeric_chat_id
```

Nếu nhấn Enter mà không nhập giá trị, lệnh vẫn có thể tạo file template rỗng. Hãy bổ sung giá trị thiếu trước khi chạy bot.

**Hành vi khi file đã tồn tại:** nếu `.env` đã tồn tại và bạn chạy `dl-bot config` mà không truyền `--token` hoặc `--chat-id`, code hiện tại không hỏi lại mà giữ nguyên file. Hãy truyền option cần cập nhật hoặc tự chỉnh sửa file.

> **Lưu ý quan trọng về việc tìm file `.env`:** source được cung cấp ghi file theo thư mục làm việc hiện tại, nhưng runtime lại nạp settings thông qua `find_dotenv()` từ module settings đã cài. Tùy vị trí cài package và cách khởi chạy, `find_dotenv()` có thể tìm từ vị trí package thay vì thư mục nơi lệnh `dl-bot config` ghi file. Source cũng không truyền đường dẫn `--env-file` tùy chỉnh sang runtime settings loader. Nếu ứng dụng báo thiếu thông tin xác thực sau khi cấu hình, hãy dùng cách thiết lập biến môi trường trực tiếp ở Cách setup 2 hoặc bảo đảm runtime tìm thấy file `.env`. Đây là giới hạn trong cách xử lý cấu hình của source, không phải lý do để đưa credential vào code.

### Bước 4: chạy bot hoặc xử lý một URL

Khởi động Telegram bot chạy liên tục:

```bash
dl-bot bot
```

Hoặc xử lý một trang bằng CLI:

```bash
dl-bot get "https://example.com/page-with-images"
```

Cả hai lệnh đều cần Telegram credentials hợp lệ khi chạy. Lệnh `get` cũng gửi PDF được tạo đến chat Telegram đã cấu hình.

## Cách setup 2: biến môi trường hoặc file `.env`

Cách này phù hợp khi bạn muốn tự quản lý cấu hình, chạy package trong môi trường triển khai hoặc không muốn phụ thuộc vào prompt của lệnh `config`.

### Cách A: thiết lập biến môi trường trực tiếp

Đây là cách đáng tin cậy nhất với package cài qua pip vì giá trị được truyền trực tiếp vào process đang chạy.

**Linux / macOS (phiên terminal hiện tại):**

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_CHAT_ID="your_numeric_chat_id"
```

**Windows PowerShell (phiên terminal hiện tại):**

```powershell
$env:TELEGRAM_BOT_TOKEN = "your_bot_token"
$env:TELEGRAM_CHAT_ID = "your_numeric_chat_id"
```

Sau đó chạy một trong hai lệnh:

```bash
dl-bot bot
```

hoặc:

```bash
dl-bot get "https://example.com/page-with-images"
```

Các ví dụ trên chỉ thiết lập biến cho phiên terminal hiện tại. Muốn lưu lâu dài, hãy cấu hình trong phần Environment Variables của hệ điều hành hoặc hosting provider.

### Cách B: tạo file `.env`

Có thể sử dụng `.env` khi file được đặt ở vị trí mà lời gọi `find_dotenv()` của ứng dụng có thể tìm thấy. Một file ở cấp project thường có dạng:

```dotenv
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_numeric_chat_id

# Tùy chọn: phần mở rộng dùng khi lưu dữ liệu ảnh đã tải (mặc định: webp)
FORMAT=webp

# Tùy chọn: URL công khai được self-ping loop trong dl_bot.wsgi sử dụng
RENDER_EXTERNAL_URL=
```

Chỉ `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` là cần thiết cho các lệnh Telegram. `FORMAT` mặc định là `webp`. `RENDER_EXTERNAL_URL` được self-ping helper sử dụng khi có giá trị.

Không commit `.env` chứa credential thật lên Git. Hãy thêm file vào `.gitignore` và giữ credential bên ngoài source code. Không giả định rằng `--env-file` của `dl-bot config` sẽ tự động khiến file tùy chỉnh đó trở thành file runtime; module settings trong source tự gọi `find_dotenv()`.

### Cách C: thiết lập biến trên Render

Khi triển khai trên Render, mở phần **Environment** của service và thêm:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Render tự cung cấp `PORT` và `RENDER_EXTERNAL_URL` cho web service. Ứng dụng đọc `PORT` trong `wsgi.py`; self-ping helper đọc `RENDER_EXTERNAL_URL`. Tham khảo [danh sách biến môi trường mặc định của Render](https://render.com/docs/environment-variables).

## Hướng dẫn CLI

Sau khi cài package, có thể sử dụng lệnh `dl-bot`.

### Trợ giúp chung

```bash
dl-bot --help
dl-bot config --help
dl-bot get --help
```

### `dl-bot config`

Tạo hoặc cập nhật file chứa thông tin xác thực:

```bash
dl-bot config
```

Các option được hỗ trợ:

| Option | Chức năng |
|---|---|
| `--token` | Truyền Telegram bot token. Nên dùng prompt ẩn khi có thể. |
| `--chat-id` | Truyền Telegram chat ID. |
| `--env-file` | Chọn file mà lệnh `config` đọc/ghi; mặc định là `.env`. Trong source được cung cấp, đường dẫn này không tự động được chuyển sang runtime settings loader. |

Ví dụ:

```bash
dl-bot config --token "YOUR_BOT_TOKEN" --chat-id "YOUR_CHAT_ID" --env-file .env
```

### `dl-bot bot`

Khởi chạy Telegram long polling:

```bash
dl-bot bot
```

Process tiếp tục chạy và chờ tin nhắn. Khi chạy trong terminal, nhấn `Ctrl+C` để dừng. Lệnh này chạy Telegram polling trực tiếp, không khởi động Flask hoặc self-ping loop của Render.

### `dl-bot get <url>`

Xử lý một trang và gửi PDF tạo được qua Telegram:

```bash
dl-bot get "https://example.com/page-with-images"
```

Các option:

| Option | Chức năng |
|---|---|
| `-o`, `--out` | Chọn đường dẫn PDF local. Mặc định: `runs/out.pdf`. |
| `--cleanup-pdf` | Xóa PDF đã chọn sau lần thử gửi Telegram. |
| `-f`, `--fast` | Có trong CLI parser, nhưng source được cung cấp chỉ có placeholder cho nhánh `fast` và không chuyển flag đã parse vào hàm xử lý. Hiện tại option này không chuyển collector sang HTML tĩnh. |

Chọn đường dẫn PDF khác:

```bash
dl-bot get "https://example.com/page-with-images" --out "output/example.pdf"
```

Xóa PDF local sau khi gửi:

```bash
dl-bot get "https://example.com/page-with-images" --out "runs/example.pdf" --cleanup-pdf
```

**Lưu ý:** `get` không phải công cụ chỉ chuyển đổi PDF local. Implementation hiện tại kiểm tra Telegram credentials và cố gắng gửi PDF đến chat Telegram đã cấu hình. PDF được giữ lại ở local trừ khi dùng `--cleanup-pdf` hoặc thư mục chứa nó bị xóa theo luồng dọn dẹp.

## Sử dụng Telegram bot

Khởi động polling process:

```bash
dl-bot bot
```

Từ chat có ID trùng với `TELEGRAM_CHAT_ID`, gửi URL thông thường:

```text
https://example.com/page-with-images
```

hoặc dùng cú pháp `/get`:

```text
/get https://example.com/page-with-images
```

Bot chỉ chấp nhận tin nhắn từ chat ID đã cấu hình. Với URL hợp lệ, bot gửi tin nhắn đang xử lý, thu thập và tải ảnh được hỗ trợ, tạo PDF rồi gửi PDF về chính chat đó. Tin nhắn không hợp lệ sẽ nhận hướng dẫn gửi URL HTTP(S) hoặc `/get <url>`.

Poller dùng Telegram `getUpdates` long-polling API với thời gian chờ mặc định 25 giây. Offset của update gần nhất được lưu trong `runs/.telegram_offset` để thông thường không xử lý lại các update cũ sau khi khởi động lại.

### Lưu ý vận hành

- Nên chỉ chạy một polling instance trên mỗi bot token trừ khi đã thiết kế cơ chế phối hợp giữa nhiều instance. Code được cung cấp không có cơ chế điều phối polling offset giữa nhiều worker.
- Process phải hoạt động liên tục thì bot mới nhận được tin nhắn. Dừng process đồng nghĩa với dừng polling.
- Cùng một chat ID được dùng để giới hạn chat gửi URL và làm nơi nhận PDF.
- Bot không có command tích hợp để kiểm tra trạng thái, thay đổi cấu hình, liệt kê job cũ hoặc chọn chat đầu ra khác.

## Triển khai trên Render

Dự án có `dl_bot/wsgi.py` để chạy Telegram bot cùng một Flask web application. Đây là cách chạy khác với việc gọi trực tiếp `dl-bot bot`.

### `wsgi.py` khởi động những gì?

Khi chạy:

```bash
python -m dl_bot.wsgi
```

module sẽ khởi động ba thành phần trong cùng một Python process:

1. Một background thread chạy `dl_telegram()` — cùng hàm Telegram polling được dùng bởi lệnh `dl-bot bot`.
2. Một background thread chạy self-ping loop từ `dl_bot/utils/cronjob/conjob.py`.
3. Flask server lắng nghe trên `0.0.0.0` tại port lấy từ biến môi trường `PORT`, hoặc `2011` nếu `PORT` chưa được thiết lập.

Flask application có endpoint:

```text
GET /ping  ->  pong
```

Self-ping loop chờ 10 giây sau khi khởi động. Nếu `RENDER_EXTERNAL_URL` có giá trị, nó gửi request đến `<RENDER_EXTERNAL_URL>/ping` rồi lặp lại sau mỗi 10 phút.

### Cấu hình Render service

Tạo một **Web Service** trên Render và kết nối repository hoặc source có chứa package launcher. Sử dụng các thiết lập sau:

| Thiết lập Render | Giá trị |
|---|---|
| Runtime | Python 3.12 trở lên |
| Build Command | `pip install dl-telegram Flask` |
| Start Command | `python -m dl_bot.wsgi` |
| Health Check Path (không bắt buộc) | `/ping` |

Cần cài thêm `Flask` vì WSGI module import Flask, trong khi metadata dependency của package trên PyPI được kiểm tra khi viết README này chưa khai báo Flask. Lệnh cài package sẽ cài các dependency đã khai báo; lệnh cài thêm cung cấp web framework mà `wsgi.py` cần.

Thêm các secret sau trong phần Environment của Render:

```text
TELEGRAM_BOT_TOKEN = your_bot_token
TELEGRAM_CHAT_ID    = your_numeric_chat_id
```

Render tự cung cấp `PORT` và `RENDER_EXTERNAL_URL` cho web service. `wsgi.py` bind tới `0.0.0.0` và đọc `PORT`, còn self-ping helper đọc `RENDER_EXTERNAL_URL`. Không hard-code bot token vào repository. Xem tài liệu chính thức [Render Web Services](https://render.com/docs/web-services) và [tham chiếu biến môi trường Render](https://render.com/docs/environment-variables).

### Khác biệt giữa `dl-bot bot` và `wsgi.py`

| Entry point | Telegram polling | Flask `/ping` | Self-ping loop |
|---|---:|---:|---:|
| `dl-bot bot` | Có | Không | Không |
| `python -m dl_bot.wsgi` | Có, trong background thread | Có | Có |

Cả hai entry point sử dụng cùng hàm `dl_telegram()`. WSGI launcher không triển khai một bot workflow độc lập thứ hai; nó bọc cùng poller bằng Flask và self-ping helper để process đồng thời cung cấp HTTP endpoint trên Render.

### Lưu ý quan trọng khi triển khai

- Thư mục có tên `cronjob`, nhưng `wsgi.py` được cung cấp không đăng ký một Render Cron Job riêng hoặc một scheduler. Vòng lặp đang hoạt động là self-ping helper, có nhiệm vụ gửi HTTP request định kỳ. Hàm `my_daily_task()` trong `conjob.py` được định nghĩa nhưng không được `wsgi.py` gọi trong source hiện tại.
- Self-ping không bảo đảm uptime liên tục. Hosting platform vẫn có thể restart hoặc dừng service theo lifecycle và giới hạn của gói dịch vụ.
- `wsgi.py` được cung cấp gọi `app.run()` tích hợp của Flask. Đây là launcher tiện dụng được dự án triển khai, nhưng không phải cấu hình production WSGI server dùng Gunicorn. Tài liệu Flask của Render khuyến nghị dùng production WSGI server như Gunicorn cho production deployment. Không tự thay Start Command thành `gunicorn ...` khi chưa điều chỉnh ứng dụng để export Flask app có thể import và quản lý bot worker phù hợp. Tham khảo [hướng dẫn triển khai Flask trên Render](https://render.com/docs/deploy-flask).
- Một process chạy cả Telegram polling thread lẫn HTTP server. Không scale service thành nhiều instance nếu chưa xử lý vấn đề polling trùng lặp và đồng bộ update offset.

## Tham chiếu cấu hình

Source định nghĩa các setting sau:

| Biến | Bắt buộc? | Mặc định | Mô tả |
|---|---:|---|---|
| `TELEGRAM_BOT_TOKEN` | Có, nếu dùng tính năng Telegram | Chuỗi rỗng | Xác thực request đến Telegram Bot API. |
| `TELEGRAM_CHAT_ID` | Có, nếu dùng tính năng Telegram | Chuỗi rỗng | Chat duy nhất được poller chấp nhận và cũng là nơi nhận message/PDF. |
| `FORMAT` | Không | `webp` | Phần mở rộng file dùng khi lưu dữ liệu ảnh đã tải. |
| `DEFAULT_IMAGE_EXTS` | Không | `.webp`, `.jpg`, `.jpeg`, `.png`, `.gif`, `.avif` | Các suffix URL được bộ lọc chấp nhận và suffix ảnh được PDF exporter nhận diện. |
| `RENDER_EXTERNAL_URL` | Không | Rỗng | URL gốc được self-ping loop dùng để request `/ping`. Render cung cấp biến này cho web service. |
| `PORT` | Không | `2011` trong code | Port mà `wsgi.py` sử dụng; Render sẽ cung cấp giá trị `PORT` của service. |
| `OUT_PATH` | Không | `imgs` | Được khai báo trong settings nhưng không được sử dụng trong luồng CLI hoặc bot của source hiện tại. |

`DEFAULT_IMAGE_EXTS` là setting dạng tuple. Nếu muốn override qua environment variables, hãy dùng định dạng mà Pydantic Settings hỗ trợ cho kiểu dữ liệu phức hợp; không bảo đảm chuỗi phân tách bằng dấu phẩy đơn giản sẽ được parse đúng.

## File đầu ra và dọn dẹp

Các đường dẫn được tính tương đối theo current working directory của process, trừ khi cung cấp đường dẫn tuyệt đối.

| Thành phần | Vị trí / hành vi |
|---|---|
| PDF từ CLI | Mặc định `runs/out.pdf`; có thể đổi bằng `--out`. |
| Ảnh tạm của CLI | Lưu trong thư mục tên UUID bên trong `runs/`, sau đó được dọn dẹp. |
| PDF từ Telegram bot | Tạo tại `runs/<update_id>/out.pdf`, gửi qua Telegram rồi thư mục update bị xóa. |
| Telegram polling offset | `runs/.telegram_offset`. |
| Application log | `dl_bot/logs/app.log` tương đối với vị trí source đã cài; logger xoay vòng file ở mức 5 MB và giữ hai bản backup. |

PDF exporter xóa thư mục ảnh đầu vào sau khi tạo PDF, kể cả khi export phát sinh exception. CLI cũng xóa thư mục làm việc tạm. Trong chế độ Telegram bot, poller xóa thư mục của từng update sau khi xử lý. Hãy sao chép PDF trước khi cleanup nếu cần lưu lại lâu dài.

## Xử lý sự cố

### `Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID`

Process chưa nhận được một hoặc cả hai giá trị bắt buộc. Kiểm tra chính tả và bảo đảm biến môi trường được thiết lập trong đúng process chạy `dl-bot`. Nếu dùng `dl-bot config`, hãy nhớ source hiện gọi `find_dotenv()` độc lập khi runtime; sau khi cài package, nó có thể không tìm thấy file `.env` được ghi ở thư mục hiện tại. Hãy thử Cách setup 2 và thiết lập biến trực tiếp trong shell hoặc hosting provider.

### Terminal không nhận diện lệnh `dl-bot`

Kiểm tra môi trường ảo đã được kích hoạt và `pip install dl-telegram` chạy thành công. Kiểm tra interpreter và package bằng:

```bash
python --version
python -m pip show dl-telegram
```

Nếu cần, đóng rồi mở lại terminal để làm mới đường dẫn tìm executable.

### Lệnh `config` không hỏi thông tin xác thực

Implementation hiện chỉ hỏi khi file môi trường đích chưa tồn tại. Nếu file đã tồn tại, hãy truyền `--token` và/hoặc `--chat-id` để cập nhật hoặc tự chỉnh file. Khi chạy runtime, hãy ưu tiên biến môi trường trực tiếp nếu settings loader sau khi cài package không tìm thấy file.

### Không khởi chạy được Chromium

Có thể cài browser binary bằng lệnh:

```bash
python -m playwright install chromium
```

Tuy nhiên, bước này là tùy chọn. Nếu browser launch thất bại, source hiện tại sẽ thử fallback HTML tĩnh. Nếu gặp import error đối với module Python `playwright`, hãy cài lại package và dependency:

```bash
python -m pip install --upgrade dl-telegram
```

### Bot không phản hồi

Xác nhận `dl-bot bot` hoặc Render service vẫn đang chạy, token chính xác và tin nhắn được gửi từ đúng chat ID trong `TELEGRAM_CHAT_ID`. Poller bỏ qua tin nhắn từ chat ID khác. Đồng thời bảo đảm bot đã được nhấn Start trong chat riêng hoặc đã được thêm vào group mong muốn.

### Không tạo được PDF hoặc không tìm thấy ảnh được đánh số

Một số nguyên nhân có thể gồm:

- Trang không có thẻ ảnh mà collector đọc được.
- Trang phụ thuộc JavaScript nhưng không được render vì Chromium chưa khả dụng.
- Static HTML fallback không nhìn thấy URL ảnh được thêm động vào trang.
- URL ảnh không kết thúc bằng một trong các suffix được cho phép.
- Tải ảnh thất bại, hoặc trang sử dụng CSS background, endpoint không có phần mở rộng hay cơ chế khác mà implementation không thu thập.

Kiểm tra output trên terminal và `dl_bot/logs/app.log` để tìm lỗi collection/download.

### Một số ảnh bị thiếu

Bộ lọc kiểm tra suffix của URL path, không kiểm tra content type thực tế của response. Endpoint ảnh hợp lệ nhưng không có suffix được hỗ trợ có thể bị loại. Ngoài ra, network response tracker của Playwright không được nối vào kết quả theo mặc định; cấu hình thông thường sử dụng URL ảnh tìm được trong DOM.

### PDF local biến mất

Kiểm tra xem bạn có dùng `--cleanup-pdf` không. Trong chế độ bot, thư mục làm việc của từng update bị xóa sau khi PDF được gửi. Trong chế độ CLI, ảnh tạm và thư mục làm việc được dọn dẹp; PDF thường còn ở `--out` đã chọn trừ khi cleanup xóa file hoặc đường dẫn output nằm bên trong thư mục bị xóa.

## Bảo mật và sử dụng có trách nhiệm

- Giữ bí mật Telegram bot token. Không công khai token trong README, issue, ảnh chụp màn hình, shell transcript hoặc source code.
- Không commit file `.env` có credential thật. Dùng biến môi trường hoặc secrets manager khi triển khai.
- Chỉ sử dụng công cụ với những trang và hình ảnh bạn có quyền truy cập và tải xuống.
- Tôn trọng bản quyền, điều khoản website, giới hạn truy cập và pháp luật áp dụng. URL công khai không mặc nhiên cấp quyền sao chép hoặc phân phối lại ảnh.
- Tránh gửi URL nhạy cảm hoặc nội dung trang bí mật vào Telegram chat mà người khác có thể truy cập.

## Ghi chú triển khai và giới hạn đã biết

Các điểm dưới đây được đối chiếu với source snapshot được cung cấp và metadata package hiện tại trên PyPI tại thời điểm chuẩn bị README. Khi source code và package metadata mô tả hai lớp khác nhau, sự khác biệt được ghi rõ.

| Khu vực | Phát hiện | Ảnh hưởng thực tế |
|---|---|---|
| Phiên bản Python | Metadata PyPI khai báo Python `>=3.12`; source cũng sử dụng câu lệnh `type` của Python 3.12. | Dùng Python 3.12 trở lên. |
| Cài đặt | Package được phát hành trên PyPI và cung cấp CLI `dl-bot` theo thông tin package. | Cài bằng `pip install dl-telegram`; không cần clone repository để dùng thông thường. |
| Browser binary tùy chọn | Collector bắt exception trong quá trình thu thập bằng Playwright và gọi `CurlCffiDOM`. | Cài Chromium bằng `playwright install chromium` là tùy chọn, nhưng trang phụ thuộc JavaScript có thể cần browser. |
| Thiếu Python Playwright module | CLI trong source import `PlaywrightDom` trước khi đi vào khối `try` thu thập bằng browser. | Fallback xử lý lỗi launch/collection của browser, nhưng không nhất thiết xử lý được trường hợp thiếu dependency Python. Hãy giữ dependency của package. |
| Hành vi `get` | Hàm `dl()` trong source kiểm tra Telegram credentials và gọi `TelegramExporter.send_document()`. | `dl-bot get` gửi PDF qua Telegram; không phải công cụ chỉ xuất file local. |
| Quyền truy cập và nơi nhận | Cùng `TELEGRAM_CHAT_ID` được truyền cho poller và exporter. | Chat được cấu hình vừa là chat đầu vào được phép vừa là nơi nhận PDF. |
| `--fast` | CLI parse flag nhưng không truyền flag vào `dl()`; nhánh `fast` chỉ là placeholder. | Trong source snapshot được cung cấp, `--fast` không thay đổi collector. |
| Dependency Flask | Metadata dependency hiện tại trên PyPI được kiểm tra khi viết README không liệt kê Flask, trong khi `dl_bot.wsgi` import Flask. | Cần cài Flask riêng khi dùng WSGI/Render launcher. |
| Nạp `.env` | `config` ghi file vào path đã chọn, trong khi runtime settings gọi `find_dotenv()` độc lập. | `--env-file` tùy chỉnh không tự động trở thành file runtime; việc tìm `.env` ở current directory sau khi cài package cũng cần được kiểm tra. Biến môi trường trực tiếp tránh được sự mơ hồ này. |
| Cấu trúc worker trên Render | `wsgi.py` khởi chạy `dl_telegram`, `self_ping` và Flask trong cùng process. | Đây là launcher kết hợp web service và bot, không phải một Render Cron Job riêng. |
| Cron helper | `my_daily_task()` tồn tại trong `conjob.py` nhưng không được gọi từ `wsgi.py` đã cung cấp. | Không nên mô tả nó như một scheduled task đang hoạt động trong source snapshot này. |
| Flask server | `wsgi.py` gọi `app.run()` tích hợp của Flask. | Đây không phải cấu hình production WSGI server dùng Gunicorn. |
| Thu thập ảnh từ network | Playwright collector có network response tracker nhưng `include_network_tail` mặc định là `False`. | Không nên cam kết mọi image response mà browser quan sát được đều sẽ có trong kết quả. |
| Lọc URL | `ImageExtensionFilter` kiểm tra suffix của URL path. | URL ảnh không có phần mở rộng hoặc có suffix không được nhận diện có thể bị loại dù response chứa dữ liệu ảnh. |
| `OUT_PATH` | Setting được khai báo nhưng không dùng trong luồng CLI hoặc bot của source. | Không nên dựa vào biến này để đổi thư mục đầu ra. |

### Những điểm nên cân nhắc cải thiện trong code

Đây là nhận xét review, không phải tính năng mà README khẳng định đã có:

1. **Làm cho việc nạp `.env` xác định rõ ràng.** Đồng bộ đường dẫn ghi file của lệnh `config` với runtime settings loader; ví dụ nạp rõ file `.env` trong current working directory hoặc truyền env-file path đã cấu hình cho settings.
2. **Triển khai hoặc loại bỏ `--fast`.** CLI hiện quảng bá option nhưng source snapshot chưa dùng nó để thay đổi collector.
3. **Khai báo Flask như optional dependency hoặc extra.** Render launcher import Flask, nhưng metadata dependency PyPI được kiểm tra chưa khai báo package này.
4. **Tách web serving và bot worker khi triển khai production.** WSGI module hiện chạy Flask built-in server và polling thread lâu dài trong cùng process. Production deployment nên dùng production WSGI server và một worker process được quản lý rõ ràng.
5. **Bổ sung test và deployment checks.** Nên có test cho env loading, browser fallback, image filtering, cleanup, Telegram polling và xử lý nhiều instance để tránh regression.

README này không khẳng định đã integration-test với Telegram service thật, mọi website mục tiêu hoặc Render deployment. Hành vi runtime cần được kiểm tra với đúng PyPI release đang triển khai, đặc biệt khi release đó khác source snapshot được cung cấp.

## Cấu trúc dự án

Source snapshot được cung cấp có cấu trúc như sau:

```text
dl-telegram/
└── dl_bot/
    ├── cli/
    │   ├── main.py                 # CLI commands và thiết lập file credential
    │   └── dl_telegram.py          # Thiết lập Telegram poller và scrape job
    ├── configs/
    │   └── settings.py             # Settings lấy từ biến môi trường
    ├── contracts/
    │   ├── schemas.py              # Collector options và data structures
    │   └── types.py                # HTML và JavaScript type aliases
    ├── plugins/
    │   ├── collectors/
    │   │   ├── playwright_dom.py   # DOM collector dùng trình duyệt
    │   │   └── curl_cffi_dom.py    # Static HTML fallback collector
    │   ├── exporters/
    │   │   ├── http_file.py        # Downloader ảnh
    │   │   ├── pdf.py              # Tạo PDF
    │   │   └── telegram.py         # Gửi message/document qua Telegram
    │   └── filters/
    │       └── ext_filter.py       # Lọc phần mở rộng URL ảnh
    ├── triggers/
    │   └── telegram_poll.py        # Telegram long polling và xử lý URL
    ├── utils/
    │   ├── app/                    # Flask endpoint và logger
    │   ├── cronjob/                # Self-ping helper
    │   └── html/                   # HTML utility
    └── wsgi.py                     # Launcher Flask + bot + self-ping
```

## Giấy phép và thông tin dự án

- **Dự án:** `dl-telegram`
- **Package index:** [PyPI – dl-telegram](https://pypi.org/project/dl-telegram/)
- **Repository:** <https://github.com/laivansam11920/dl-telegram>
- **Giấy phép trong source metadata được cung cấp:** MIT
- **Tác giả trong source metadata được cung cấp:** Lai Van Sam