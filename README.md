# Dinuś

Dinuś is a small Discord bot that posts random facts about dinosaurs in Polish, paired with an illustration from Wikimedia Commons. It is designed to run on a Raspberry Pi as a systemd service and to work from bundled content only at runtime.

## What it does

- Adds a guild slash command: `/dinuś`.
- The command works only in the configured channel and only in the configured guild. A public embed is posted in that channel; elsewhere the bot answers with an ephemeral message explaining where to use it.
- Each post is an embed with:
  - a moss-green accent and the dinosaur's Polish name as a link to its Commons file page,
  - a Polish fact,
  - an author line in the form `Ilustracja: {author} · {license}` linking to the license,
  - a bundled image attachment,
  - the footer `Dinuś · Wikimedia Commons`.
- Posts are drawn without repeats until every ready fact has been used. The deck is shuffled again after it is exhausted, and the remaining deck survives restarts.
- No privileged Discord intents are required. The bot needs View Channels, Send Messages, Embed Links, and Attach Files.
- Runtime does not download images or call external APIs. It only talks to Discord. Content importing is a separate manual script.

The source backlog comes from the dinosaur list at
`https://raw.githubusercontent.com/shultztom/dinosaur-fact-api/refs/heads/main/List%20of%20Dinosaurs.txt`.
The upstream list is not redistributed; only source names and our own Polish content are stored.

## Repository layout

```text
assets/dinosaurs/        Bundled JPEG illustrations for ready facts
data/catalog.json        Backlog and published facts, validated at startup
data/missing_images.txt  Generated report of entries without images
deploy/                  systemd unit and environment template
scripts/                 Source import, report generation, content check
src/dinus_bot/           Bot code
tests/                   pytest suite
```

## Content model

`data/catalog.json` has one entry per source dinosaur. Each entry has one of four statuses:

- `draft`: imported from the source list, not yet prepared.
- `needs_image`: Polish text is ready, but an image is still missing.
- `excluded`: intentionally excluded, with an `excluded_reason`.
- `ready`: display name, Polish fact, image credit, and bundled image are all present. Only `ready` entries are published.

Entry fields:

```json
{
  "id": "tyrannosaurus-rex",
  "source_name": "Tyrannosaurus Rex",
  "status": "ready",
  "display_name": "Tyranozaur",
  "fact_pl": "Polski fakt o dinozaurze.",
  "image": {
    "file": "assets/dinosaurs/tyrannosaurus-rex.jpg",
    "author": "Wikimedia author",
    "license": "CC BY 3.0",
    "license_url": "https://creativecommons.org/licenses/by/3.0",
    "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg"
  },
  "excluded_reason": null
}
```

Image requirements enforced by the content check:

- `file` is a relative path under `assets/dinosaurs/`.
- The extension is `.jpg`, `.jpeg`, `.png`, or `.webp`.
- The file exists and is at most 1,048,576 bytes.
- `license_url` and `source_url` are `http(s)` URLs.
- `fact_pl` is at most 600 characters and the credit line is at most 256 characters.

The current catalog covers all 756 entries parsed from the upstream list. The launch batch has 30 `ready` entries; the remaining 726 are `draft`.

### Content workflow

Fetch or import the upstream list and merge it into the catalog. Existing entries are preserved; new source entries are added as drafts:

```bash
.venv/bin/python scripts/import_source.py
# Or with a local copy:
.venv/bin/python scripts/import_source.py --source-file /path/to/List\ of\ Dinosaurs.txt
```

Prepare entries by editing `data/catalog.json`, adding the corresponding files to `assets/dinosaurs/`, and then regenerate and validate the report:

```bash
.venv/bin/python scripts/update_missing_report.py
.venv/bin/python scripts/check_content.py
```

`data/missing_images.txt` is generated from the catalog. Do not edit it by hand. Entries in `needs_image` and `draft` without an image are listed there.

To add a future batch, give each entry a Polish display name and checked Polish fact, add an image file, fill in the `image` credit block, and set `status` to `ready`. Upstream fact text is only a starting point; some entries are jokes, outdated, or not actually dinosaurs. Use `excluded` for non-dinosaurs and `needs_image` when text is ready but no suitable image exists.

## Local development

Requirements: Python 3.11 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

Export the environment variables shown in `.env.example` (the process reads the environment directly; it does not load `.env` files itself):

```bash
export DISCORD_BOT_TOKEN='your-bot-token'
export DISCORD_GUILD_ID='123456789012345678'
export DISCORD_CHANNEL_ID='123456789012345678'
export DINUS_STATE_DIR="$PWD/.state"
export DINUS_LOG_LEVEL=INFO
```

Run the bot from the repository root:

```bash
.venv/bin/python -m dinus_bot
```

If the working directory is not the repository root, set `DINUS_CONTENT_ROOT=/path/to/repository`.

Run checks:

```bash
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python scripts/check_content.py
```

The bot validates `data/catalog.json`, its image files, and the generated missing-image report at startup. On startup it also syncs the guild-scoped `/dinuś` command to `DISCORD_GUILD_ID`.

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Yes | Discord bot token. Never commit the real value. |
| `DISCORD_GUILD_ID` | Yes | Discord server ID where the command is registered and allowed. |
| `DISCORD_CHANNEL_ID` | Yes | Dedicated channel ID where `/dinuś` may post. |
| `DINUS_STATE_DIR` | No | Directory for the persisted deck. Defaults to `$XDG_STATE_HOME/dinus-bot` or `~/.local/state/dinus-bot`. |
| `DINUS_LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. Defaults to `INFO`. |
| `DINUS_CONTENT_ROOT` | No | Repository/content directory if not starting from it. Defaults to the current working directory. |

The persistent state is a single `deck.json` in the state directory, written atomically with mode `0600` and updated after every draw. No database is used.

## Discord setup

1. Create an application in the Discord Developer Portal and add a bot user.
2. Copy the bot token into `DISCORD_BOT_TOKEN`.
3. Invite the bot to your server with the `bot` and `applications.commands` scopes and the permissions View Channels, Send Messages, Embed Links, and Attach Files.
4. Enable Developer Mode in Discord, copy the server ID and the channel ID, and set `DISCORD_GUILD_ID` and `DISCORD_CHANNEL_ID`.
5. Do not enable privileged intents; none are needed.

The slash command is registered per guild and synced when the bot starts.

## Raspberry Pi deployment

The provided unit is in `deploy/dinus-bot.service`. It runs as the unprivileged `dinus` system user, keeps code in `/opt/dinos-bot`, reads secrets from `/etc/dinos-bot/dinus-bot.env`, and stores state in `/var/lib/dinos-bot` via systemd's `StateDirectory`.

On the Pi, from a checkout of this repository:

```bash
sudo useradd --system --home-dir /var/lib/dinos-bot --shell /usr/sbin/nologin dinus
sudo mkdir -p /opt/dinos-bot /etc/dinos-bot
sudo rsync -a --delete --exclude .git --exclude .venv ./ /opt/dinos-bot/
sudo python3 -m venv /opt/dinos-bot/.venv
sudo /opt/dinos-bot/.venv/bin/pip install --upgrade pip
sudo /opt/dinos-bot/.venv/bin/pip install /opt/dinos-bot

sudo install -m 600 /opt/dinos-bot/deploy/dinus-bot.env.example /etc/dinos-bot/dinus-bot.env
sudoedit /etc/dinos-bot/dinus-bot.env

sudo install -m 644 /opt/dinos-bot/deploy/dinus-bot.service /etc/systemd/system/dinus-bot.service
sudo systemctl daemon-reload
sudo systemctl enable --now dinus-bot.service
```

Check status and logs:

```bash
sudo systemctl status dinus-bot.service
sudo journalctl -u dinus-bot.service -f
```

To deploy new content or code, update `/opt/dinos-bot` and restart:

```bash
sudo systemctl restart dinus-bot.service
```

The deck state in `/var/lib/dinos-bot` remains intact across restarts and deployments.
