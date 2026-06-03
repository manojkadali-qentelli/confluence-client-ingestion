# Confluence MCP Batch Ingestion

This repository contains the batch-ingestion layer for Confluence data that reuses the same Confluence MCP server API as the interactive Claude workflow.

The design is intentionally hybrid:

- The MCP server remains the interactive source for Claude and other real-time clients.
- The batch ingestion worker talks to the MCP server over HTTP JSON-RPC.
- PostgreSQL is the system of record for the synchronized Confluence domain data.
- The code is structured so it can be wired into an existing FastAPI/Alembic backend, such as the boilerplate in `SWA QMR code/ai-coe-poc-swa-qmo/backend`.

## Architecture Decision

### Chosen ingestion path

Use the HTTP MCP client for batch ingestion.

Why:

- Reuses the same tool surface the MCP server already exposes.
- Keeps the interactive server and the batch pipeline aligned.
- Avoids direct coupling to internal Confluence API wrappers.
- Makes the ingestion worker deployable independently of the MCP host.

### Traversal strategy

Use breadth-first traversal for the ingestion queue, with recursive expansion only for child pages.

Why:

- Easier to throttle and retry at page or space boundaries.
- Better for large Confluence hierarchies.
- Fits Airflow task fan-out patterns.

### Data scope

Store the following entities in PostgreSQL:

- users
- spaces
- pages
- page hierarchy links
- comments
- attachments
- labels
- permissions / access details for pages and spaces when the MCP server exposes those tools
- denormalized read-permission user-name lists on spaces and pages for quick resource-page rendering
- sync runs and sync cursors

### Error policy

- Retry transient failures per entity fetch.
- Continue on error for non-critical children so one broken page does not stop the whole sync.
- Persist sync failures in the database for later replay.
- Treat permissions as an optional ingestion lane. If the Confluence MCP server does not expose page or space permission tools, the batch job skips them and continues with user, space, page, comment, attachment, and label ingestion.

## Database Architecture

### Core tables

- `confluence_sync_runs`
- `confluence_sync_cursors`
- `confluence_users`
- `confluence_spaces`
- `confluence_pages`
- `confluence_comments`
- `confluence_attachments`
- `confluence_labels`
- `confluence_page_labels`
- `confluence_space_permissions`
- `confluence_page_permissions`

The space/page tables also carry a `read_permission_user_names` JSON column so the current read-access users can be shown without joining back through the permission rows. Permission tables store the MCP permission ID, principal display name, and target type alongside the raw payload.

### Relationships

- One user can own many spaces and author many pages or comments.
- One space contains many pages.
- One page can have many child pages.
- One page can have many comments and attachments.
- Labels are many-to-many with pages.
- Permissions are stored as scoped access rows for both spaces and pages.
- Sync runs track one ingestion execution end to end.

## Proposed repository layout

```text
src/
  confluence_batch_ingestion/
    __init__.py
    config.py
    database.py
    mcp_client.py
    traverser.py
    transformer.py
    sync_service.py
    repositories.py
    cli.py
    models/
      __init__.py
      entities.py
apps/
  airflow/
    dags/
      confluence_sync_dag.py
tests/
  confluence_batch_ingestion/
```

## Runtime flow

1. The CLI or Airflow DAG starts a sync run.
2. The HTTP MCP client fetches current user, spaces, pages, children, comments, attachments, and permissions.
3. The traverser builds a nested tree representation.
4. The transformer normalizes raw API payloads into persistence-ready records.
5. The repository layer upserts the records into PostgreSQL.
6. Sync metadata and errors are written back to the database.

## Integration with the existing boilerplate backend

The ingestion code is designed to reuse the same PostgreSQL instance that the existing FastAPI/Alembic backend already expects.

The clean integration point is:

- keep the ingestion package in a separate module
- point it at the same `DATABASE_URL`
- run its own migration set for the Confluence tables
- optionally mount the Airflow DAG in a shared orchestration environment

## Run locally

Set the environment variables for PostgreSQL and the MCP server, then run the following setup flow from the repository root.

Start by copying the example file to a real local `.env` file:

```powershell
Copy-Item .env.example .env
```

### 1) Create a local uv environment

```powershell
uv venv
```

This creates `.venv` in the repository root.

### 2) Install/sync dependencies into that environment

```powershell
uv sync
```

This project keeps the main ingestion environment focused on PostgreSQL, MCP, and the batch worker. Airflow is intentionally not bundled into the same dependency set because current Airflow releases conflict with SQLAlchemy 2.x.

### 3) Activate the environment in PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4) Set the required environment variables

At minimum, define the PostgreSQL connection and MCP endpoint:

```powershell
$env:DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/confluence_ingestion"
$env:MCP_URL = "http://127.0.0.1:8007/mcp"
```

Make sure PostgreSQL is already running before you start the CLI. If nothing is listening on `localhost:5432`, the sync will fail with a connection refused error.

If you use the provided `docker-compose.yml`, connect pgAdmin to the `confluence_ingestion` database. That is where the ingestion job will create the Confluence tables.

If you prefer host/user/password variables instead of `DATABASE_URL`, the app also reads:

- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`

### 5) Run the ingestion CLI

```bash
uv run python -m confluence_batch_ingestion.cli --mcp-url http://127.0.0.1:8007/mcp
```

If you already activated `.venv`, you can also run:

```powershell
python -m confluence_batch_ingestion.cli --mcp-url http://127.0.0.1:8007/mcp
```

The CLI will connect to the MCP server, crawl the Confluence tree, and persist the result to PostgreSQL.

### Notes

- Use `uv add python-dotenv` only if you deliberately removed it from the dependency list; the package name for the environment loader is `python-dotenv`, not `dotenv`.
- If you want Airflow later, run it in a separate environment or a separate project so it does not force a conflicting SQLAlchemy version into this ingestion stack.
