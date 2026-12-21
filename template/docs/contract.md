Serves q-circle standard stage 1: versioned API contract.

# __APP_TITLE__ API contract v0.1.0

## Authentication

`Authorization: Bearer <token>`; nonempty tokens configured as APP_TOKEN_<CALLER>. Missing, malformed or invalid tokens return 401 with WWW-Authenticate: Bearer. Caller names and tokens are never logged together. Static shell assets are public.

## GET /health

200 JSON: `{"status":"ok","version":"0.1.0","store":0}`. The version comes from __APP_PKG__.__version__; store is the count of rows in the example items table. Failures querying the store surface as server errors. Clients must not cache this endpoint.

## Compatibility policy

Fill in before extending the API. Unknown newer database schemas refuse startup.

## Changes

### 0.1.0

The health endpoint and the app shell.
