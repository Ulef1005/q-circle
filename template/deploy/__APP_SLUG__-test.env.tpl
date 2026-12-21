# Test's settings. Test has tokens of its own, never one of prod's, and no token for a real account elsewhere.
APP_TOKEN_HEALTH=secret:file:~/.config/__APP_SLUG__-test/token-health
APP_TOKEN_TEST=secret:file:~/.config/__APP_SLUG__-test/token-test
APP_HOST=127.0.0.1
APP_PORT=__APP_TEST_PORT__
APP_DB=~/.local/share/__APP_SLUG__-test/__APP_SLUG__.db
