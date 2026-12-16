# reelbarrow

A wheelbarrow for reels: it files what
[automatic-ripping-machine](https://github.com/automatic-ripping-machine/automatic-ripping-machine)
rips into an archival video library. It identifies films and episodes, keeps each
disc's raw copy beside its transcode, writes sidecars that any player can read,
and asks a person only when it cannot be excellently sure.

It is built for one home server's Kubernetes cluster, and is in its dry-run
phase: it plans, records, and changes nothing. One film has been filed for real,
by a deliberate run with dry run turned off for it, to prove the write path.

- [docs/usage.md](docs/usage.md): its commands and settings, and how to read a
  plan
- [docs/design.md](docs/design.md): what it does and why, with the evidence
- [docs/architecture.md](docs/architecture.md): the code's modules, and how
  far the design is built
- [docs/exporter.md](docs/exporter.md): the sidecar that copies ARM's jobs out as
  manifests
- [docs/replay.md](docs/replay.md): planning recorded cases again, and the
  corpus they make
- [docs/releasing.md](docs/releasing.md): how versions are cut and deployed
- [todos/](todos/README.md): the work remaining, one spec per step

## Running it

reelbarrow is a command run on a schedule: each run plans every manifest,
files what the gate passes, and exits. [`compose.yaml`](compose.yaml) is an
example, in dry run with the share mounted read-only, for cron or a systemd
timer to start:

```bash
VIDEO_ROOT=/path/to/video docker compose run --rm reelbarrow
```

`VIDEO_ROOT` holds ARM's output and the `movies/` and `shows/` libraries, on one
filesystem. `TMDB_TOKEN`, TMDB's API Read Access
Token, is what identifies films, and `FANART_KEY`, fanart.tv's personal API
key, is what filing fetches artwork with.

Planning also asks [TheDiscDB](https://thediscdb.com) what each disc's titles
are, to name a film's extras. It needs no key, but it needs to reach
`thediscdb.com`, and it sends only the disc's content hash. A manifest whose
TMDB or TheDiscDB doesn't answer is left unplanned, with the reason, and the
command exits 1; the next run plans it again. A disc TheDiscDB doesn't know is
an answer, and its extras take fallback names.

Then:

```bash
docker compose exec reelbarrow reelbarrow plan    # every manifest's plan
docker compose exec reelbarrow reelbarrow file    # each automatic plan carried out;
                                                  # in dry run, every change refused
```

Every command, setting, and exit status is in [docs/usage.md](docs/usage.md).

### Plex's token

Filing live ends by asking Plex to scan the film's folder, which needs
`PLEX_URL`, `PLEX_PATHS`, and `PLEX_TOKEN`. Plex has no page that issues API
keys: each app that signs in to an account gets a token of its own. So
reelbarrow gets its own by signing in as a device named "reelbarrow", through
Plex's PIN flow ([*Authenticating with
Plex*](https://forums.plex.tv/t/authenticating-with-plex/609370)). It then
appears under Plex Web's **Settings → Authorized Devices**, where it can be
revoked without affecting any other app's token. Sign in as the account that
owns the server, because a managed or home user can't start a scan.

In bash, with `curl` and `jq`:

```bash
CLIENT=reelbarrow-$(uuidgen)
read -r ID CODE < <(curl -s -X POST https://plex.tv/api/v2/pins \
  -H 'Accept: application/json' \
  -d strong=true -d X-Plex-Product=reelbarrow \
  -d "X-Plex-Client-Identifier=$CLIENT" | jq -r '"\(.id) \(.code)"')
echo "https://app.plex.tv/auth#?clientID=$CLIENT&code=$CODE&context%5Bdevice%5D%5Bproduct%5D=reelbarrow"

# Open that link, sign in, then:
curl -s "https://plex.tv/api/v2/pins/$ID" \
  -H 'Accept: application/json' \
  -H "X-Plex-Client-Identifier: $CLIENT" | jq -r .authToken
```

The last command prints the token. If it prints `null`, the sign-in hasn't
completed yet. A PIN expires within minutes, and plex.tv then answers "Code not
found or expired"; start again from the top in that case. Every step must run
in the same shell, since the last one has to send the `CLIENT` the first one
did.

## Development

```bash
devenv shell                   # Python, uv, ffmpeg, chromaprint
devenv test                    # every hook over every file, as CI runs it
reelbarrow plan                # plan every manifest; change nothing in the library
```

The secrets it reads are declared in [`secretspec.toml`](secretspec.toml), and
kept in your system keyring rather than a file. Store each once, then give it
only to the command that needs it:

```bash
secretspec set REELBARROW_TMDB_TOKEN               # prompts; not echoed
secretspec set REELBARROW_FANART_KEY
secretspec run -- reelbarrow plan path/to/manifest.json
```

The tests need none of them.

## Licence

MIT
