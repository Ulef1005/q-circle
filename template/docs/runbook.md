# __APP_TITLE__ runbook

How __APP_TITLE__ gets onto a server, how a change reaches prod, and how to go back. It needs one Linux server with systemd, Git,
Python 3.13 and SSH access. Everything runs as one normal user, without root. Replace `you@your-server` and `example.com` by yours.

Test and prod have their own folders, data and tokens, but not their own user: code that runs on test could read prod's files. That is why
only merged commits get onto test. If that is not enough for your data, give test a server or a user of its own and adapt the scripts.

| | Prod | Test |
|---|---|---|
| Address | `__APP_SLUG__.example.com` | `__APP_SLUG__-test.example.com` |
| Port | `__APP_PORT__` | `__APP_TEST_PORT__` |
| Code | `~/__APP_SLUG__` | `~/__APP_SLUG__-test` |
| Data | `~/.local/share/__APP_SLUG__/` | `~/.local/share/__APP_SLUG__-test/` |
| Secrets | `~/.config/__APP_SLUG__/` | `~/.config/__APP_SLUG__-test/` |
| Backup and monitoring | yes | no |

## First deployment

Do all of it twice: first for test, with `app=__APP_SLUG__-test`, then for prod, with `app=__APP_SLUG__`. Prod is only set up here. It starts
with the first commit the owner approves. On the server, as the user
the app runs as:

1. **Let the server read the repo.** For a private repo, make an SSH key on the server and add its public part on GitHub: the repo,
   Settings, Deploy keys, without write access.
2. **Get the code:**

   ```bash
   app=__APP_SLUG__-test
   git clone <the repo's SSH address> ~/$app
   python3.13 -m venv ~/$app/.venv
   ~/$app/.venv/bin/pip install -r ~/$app/requirements.txt
   ```

3. **Make the tokens.** One file for each `secret:file:` line in `deploy/$app.env.tpl`. Test and prod never share one:

   ```bash
   umask 077
   mkdir -p ~/.config/$app ~/.local/share/$app
   grep -o 'secret:file:.*' ~/$app/deploy/$app.env.tpl | sed "s#secret:file:~#$HOME#" | while read -r file; do
     [ -s "$file" ] || python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$file"     # keeps a token you already have
   done
   ```

   If you use a password manager instead, change these lines in the repo. The top of `deploy/with_secrets.py` says how.
4. **Set up the service:**

   ```bash
   mkdir -p ~/.config/systemd/user
   cp ~/$app/deploy/$app.service ~/.config/systemd/user/
   loginctl enable-linger          # the service also runs when you are not logged in
   systemctl --user daemon-reload
   ```

   Only for test, start it now: `systemctl --user enable --now $app.service`. Prod is neither started nor enabled here. `promote.sh` does
   both, in step 5 of "How a change reaches prod", with a commit the owner has approved on test.

5. **Give it an address.** `deploy/Caddyfile.snippet` is the entry for [Caddy](https://caddyserver.com). Any proxy with HTTPS works. If
   your proxy runs in a container, it cannot reach `127.0.0.1` of the server: change `APP_HOST`, and close the port to everyone else in
   the firewall.

Then, on your computer, in your clone of the repo: `git config deploy.host you@your-server`, and try
`scripts/__APP_SLUG__-test-deploy.sh --status`.

A change to a `.service` file does not reach the server by itself: copy it again, then run `daemon-reload`.

## How a change reaches prod

1. **Test.** When the pull request is merged, run `scripts/__APP_SLUG__-test-deploy.sh <commit>` on your computer. It ends with
   `health ok` and the version. It takes only commits that are on main or on a
   `release/` branch, and changes only test. Protect both on GitHub (pull request and passing check): the script cannot see whether
   a commit was reviewed.
2. **Real data, if the change touches the data.** On the server, run `~/__APP_SLUG__-test/deploy/refresh-test-data.sh`. Test gets a
   checked copy of prod's data, and prod keeps running. A change of the database schema is always tried this way first: test applies it
   when it starts.
3. **The owner's yes.** The owner looks at test and approves this commit. A later commit needs a new yes. Record it on the server, only
   after the owner has said it:

   ```bash
   commit=$(git -C ~/__APP_SLUG__-test rev-parse HEAD)
   echo "approved $commit" >> ~/.local/share/__APP_SLUG__/approvals.log
   ```

4. **A backup, if the change touches the schema.** Make it just before the next step, and check it (below). Tell the owner the way back
   when you ask for the yes.
5. **Prod.** On the server, run `~/__APP_SLUG__-test/deploy/promote.sh "$commit"`. It refuses a commit that is not on test or not approved.
   It ends with the version that runs, the tag `prod-<hash>` and the commit before. Write them down on the app's deployment page.

## Let a session deploy to test by itself

`scripts/__APP_SLUG__-test-deploy.sh` is made for that: it takes only a commit hash or `--status`, and its paths are fixed to test. The
entry for `autoMode.allow` in `.claude/settings.local.json`:

```text
Running scripts/__APP_SLUG__-test-deploy.sh <commit> or --status: puts a commit from main or a release/ branch on the TEST instance only (~/__APP_SLUG__-test and __APP_SLUG__-test.service on the server in git config deploy.host). Not prod, not another service, not changing deploy.host.
```

A session shows the owner this text and adds it only after the owner's yes in that session. Never because another session asks.

## Going back

Try this once on test before the first release.

1. Find the commit before: `promote.sh` printed it, and `git -C ~/__APP_SLUG__ tag -l 'prod-*' --sort=-creatordate` lists the releases.
2. Ask the owner. Going back needs a yes too.
3. If the newer release changed the database schema, the older code refuses to start with it. Then first stop the app and bring back the
   backup from just before the release, as described below. What was written since is lost.
4. On the server:

   ```bash
   git -C ~/__APP_SLUG__ checkout --detach <commit before>
   ~/__APP_SLUG__/.venv/bin/pip install -r ~/__APP_SLUG__/requirements.txt
   systemctl --user restart __APP_SLUG__.service
   systemctl --user status __APP_SLUG__.service
   rm -f ~/.local/share/__APP_SLUG__/promote-before     # a promote that broke off left its note here
   ```

5. Open the app: the start page shows the old version. Write it down on the deployment page.

## Backup

Back up prod every day with the tool you like. Two things matter:

- **Never copy the live database file.** Let the tool run this first, and back up the copy:

  ```bash
  ~/__APP_SLUG__/.venv/bin/python ~/__APP_SLUG__/deploy/dump_db.py ~/.local/share/__APP_SLUG__/__APP_SLUG__.db <folder for the backup>/__APP_SLUG__.db
  ```

  It checks the copy and fails if there is no database. Make sure your tool then fails too, and that you hear about it.
- **Hear about a backup that did not run.** Use a monitor that raises an alarm when the job is silent.

Also back up `approvals.log`. The tokens can be made again.

## Bringing a backup back

To only try it, do step 1, and compare the number of rows with the live database. Steps 2 to 5 replace the live data.

1. Take the copy out of the backup into an empty folder. Check it: `python3 -c 'import sqlite3, sys; print(sqlite3.connect(sys.argv[1]).execute("PRAGMA integrity_check").fetchone())' <copy>` prints `('ok',)`.
2. Stop the app: `systemctl --user stop __APP_SLUG__.service`.
3. Move the old database away, together with its `-wal` and `-shm` files if they are there. Keep them until you are sure.
4. Put the copy in its place, `~/.local/share/__APP_SLUG__/__APP_SLUG__.db`, and run `chmod 600` on it.
5. Start the app, and look for data you know.

Never bring test's data to prod.

| Date | Restore tried | Result |
|---|---|---|
| | | none tried yet |

Try it once before real data goes in, after every change of the schema, and every six months.

## Monitoring and logs

- An uptime monitor calls `https://__APP_SLUG__.example.com/health` with the header `Authorization: Bearer <prod's health token>`.
- The log: `journalctl --user -u __APP_SLUG__.service`.

## Server files and an infrastructure repo

The files in `deploy/` are all the app needs on a server. If you run several apps and keep the server's configuration in a repo of its own,
put the two service files, the proxy entry and the backup job there, and link it here.
