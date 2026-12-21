Serves q-circle standard stage 3: data model and store ownership.

# __APP_TITLE__ data model

## Stores and writers

SQLite: `~/.local/share/__APP_SLUG__/__APP_SLUG__.db` (override with APP_DB). Sole writer: __APP_PKG__ backend; the migration runner owns schema changes. WAL mode; schema version in PRAGMA user_version.

## Tables

### items (migration 1)

- `id`: INTEGER PRIMARY KEY; row identity.
- `title`: TEXT NOT NULL; example item title.
- `created`: TEXT NOT NULL; UTC ISO-8601 timestamp, provided by the eventual writer.

## Future fields and retention

Fill in before adding product data. No item API exists yet.
