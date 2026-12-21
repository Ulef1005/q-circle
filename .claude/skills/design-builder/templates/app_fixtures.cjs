// Synthetic API answers for app_check.cjs in mock mode (APP.api set): the same sample content the approved frames show, in the
// shape the API returns it. No real personal, health or location data (DESIGN-CHECK § Content). Copy to
// design/sources/app_fixtures.cjs.
// FIXTURES answers every state; a state's `api` table overrides it. A key is "METHOD /path", `*` one path segment.
// An answer is { json, status } | { pending: true } (never answers) | { abort: true } (network down), or a function of the
// request URL returning one of those. A call with no answer fails the shot as "unmocked", so a new API call shows up at once.
// STATES here are merged into app_check.cjs's own and win on a clash. State fields: time (ISO, default APP.time), token
// (false: none stored), noStorage, storage ({ key: value } stored before load), hash (location hash), overlay (viewport shot),
// steps (async page => ... after load), api (overrides).

const FIXTURES = {
  'GET /health': { json: { status: 'ok', version: '0.0.0' } },
  // 'GET /items': { json: [{ id: '1', name: 'Sample item' }] },
  // 'GET /items/*': (url) => ({ json: { id: url.pathname.split('/').pop(), name: 'Sample item' } }),
};

const STATES = {
  // '01-Launch/default': { token: false },
  // '03-Home/offline': { api: { 'GET /items': { abort: true } } },
  // '03-Home/pending': { api: { 'GET /items': { pending: true } } },
  // '03-Home/rejected': { api: { 'GET /items': { status: 401, json: { code: 'unauthorized', message: 'Token rejected.' } } } },
};

module.exports = { FIXTURES, STATES };
