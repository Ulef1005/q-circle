# Prod's settings. No secret goes in here, only where it is (deploy/with_secrets.py).
# One token for each caller: APP_TOKEN_<CALLER>. The health token is for deploy/health.py and your uptime monitor.
APP_TOKEN_HEALTH=secret:file:~/.config/__APP_SLUG__/token-health
APP_TOKEN_PHONE=secret:file:~/.config/__APP_SLUG__/token-phone
APP_HOST=127.0.0.1
APP_PORT=__APP_PORT__
APP_DB=~/.local/share/__APP_SLUG__/__APP_SLUG__.db
