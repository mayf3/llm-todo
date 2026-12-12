# LLM Todo

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A local-first task management and life planning workspace powered by LLM.

一个本地优先的 LLM 任务与人生规划工作台。

## Features

- 📋 **Task Management** — CRUD tasks with priorities, tags, horizons, and areas
- 🤖 **Multi-Agent Support** — Each agent gets JWT auth, task views, and assignment tracking
- 🧠 **LLM Provider Integration** — Plug in OpenAI / DeepSeek / GLM for AI-assisted planning
- 📅 **Time Horizons** — Week / Month / Quarter / Year / Lifetime task scoping
- 🔗 **Task Relations** — Auto-compile related tasks with blocked-by / conflicts-with links
- 📊 **Web Dashboard** — Built-in HTML dashboard with Gantt chart, task board, and chat
- 💬 **Chat Interface** — Natural language task creation and management
- 🔄 **Remote Sync** — Sync tasks between instances

## Quick Start

Use Python 3.11–3.13 and Git in a fresh checkout. The server and
[static export](#static-frontend) use the Python standard library.
Choose a private, unique local access token. Type it at the hidden input below
and use the same value when the dashboard prompts you.

```bash
# Clone
git clone https://github.com/mayf3/llm-todo.git
cd llm-todo

# Bash or Zsh, enter the token and press Return
read -rs LLM_TODO_TOKEN
export LLM_TODO_TOKEN
python3 scripts/llm_todo_server.py
```

Open `http://127.0.0.1:8720/`. With no task data the list is empty. The server
requires a token even without a model provider. Use a trusted browser profile
because the web client remembers the token for this origin.

### Environment Variables

```bash
export OPENAI_API_KEY=...          # OpenAI provider
export OPENAI_COMPAT_API_KEY=...   # DeepSeek or other OpenAI-compatible API
export GLM_API_KEY=...             # Zhipu GLM provider
export LLM_TODO_MODEL=gpt-5.4-mini
export AGENT_CHAT_BASE_URL=http://127.0.0.1:8710
```

Default: when no model key is set, the system uses a local rule-based planner that supports task creation, listing next steps, and planning summaries via chat.

## Static frontend

[web/](web/) is the only maintained frontend source. Consumers of
[llm-todo-html](https://github.com/mayf3/llm-todo-html) can use the same flat
file layout. The built-in server already serves these pages. For separate
hosting, build from a reviewed commit in this repository.

```bash
python3 scripts/export_web.py
python3 scripts/export_web.py --check
```

Both commands print the full commit, SHA-256 and archive name. Keep this
record with `dist/llm_todo-web-<commit>.tar.gz`. The archive contains the
11 named HTML, JS and CSS assets plus the [MIT license](LICENSE). The
[exporter](scripts/export_web.py) reads Git blobs at HEAD, ignoring local
edits, configuration and task data. Update its file list and the export tests
when adding assets. Verification rebuilds and compares the complete archive
without extracting or changing it. Use the same Python and zlib versions
when comparing bytes. The archive step of `sync_remote.sh` also uses committed
assets and keeps its timestamped name. Use the exporter directly for local
builds, since the sync script can also send files or data.

Extract the verified archive into a fresh site root. Keep the license and
serve the following routes alongside the corresponding LLM Todo server.

| URL | File or service |
| --- | --- |
| `/`, `/index.html` | `index.html` with `#tasks`, `#planning` and `#chat` tabs |
| `/character`, `/map`, `/skill-tree` | Matching HTML files, also with trailing slash |
| `/design/` | `design.html` |
| Direct `*.html`, `*.js`, `*.css` URLs | Files at the site root |
| `/api/*` | Same-origin backend, preserving methods, queries and authorization |

A file server alone cannot supply the API. Changing CORS settings does not
redirect root-relative requests. Separate domains need their own same-origin
API route. Subdirectory-only hosting is unsupported. Check that an authorized
`/api/state` request returns JSON, the dashboard shows the expected task
count, and the character and map views open. A rejected request must not be
mistaken for an empty list.

Keep the last working archive and its compatible backend. To rebuild it,
set `REV` to the recorded full commit available locally and run both commands
with `--revision "$REV"`. Use `--output FILE` for a renamed archive.
Switch the site root back to the complete verified version and repeat the
checks. Keep task data and configuration separate throughout. This build
does not publish a release or change the old repository or its URLs.

### Verification and feedback

```bash
python3 -m unittest discover -s tests -v
```

The suite checks the committed export with a temporary server. For the
optional browser test, make Node.js, the `playwright` module and Chromium
available locally and run `LLM_TODO_BROWSER_TEST=1 python3 tests/test_web_export.py -v`.
Set `LLM_TODO_BROWSER_CHANNEL=chrome` to use an installed Chrome. The test
uses synthetic tasks and a fresh browser context.

See [CONTRIBUTING.md](CONTRIBUTING.md) for changes and
[Issues](https://github.com/mayf3/llm-todo/issues) for reproducible bugs.
Share only synthetic examples. Do not post credentials, task data or
sensitive reports in public issues.

## Project Structure

```
llm-todo/
├── scripts/           # Python server
│   └── llm_todo_server.py
├── web/               # HTML dashboard
│   ├── index.html
│   ├── app.js
│   └── shared.js
├── data/              # Runtime data (gitignored)
├── todo/              # Planning docs
│   ├── horizons/      # Week/Month/Quarter/Year/Lifetime
│   └── areas/         # System/Life/Dev/Work
├── schema/            # JSON schemas
└── docs/              # Documentation
```

## Architecture

- `llm_todo` — Tasks, planning, personal long-term context, write strategies
- `llm_agent_chat` — Chat UI, provider adapter, tool manifest protocol (sibling project)

## License

[MIT](LICENSE)
