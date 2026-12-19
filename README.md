# Dinuś

Dinuś is a small Discord bot that posts random facts about dinosaurs in Polish with an image from Wikimedia Commons. It runs on a Raspberry Pi as a systemd service. At runtime it uses only bundled content.

## What it does

- Adds one server slash command, `/dinuś`.
- The command works only in the configured server and dedicated channel. The bot posts the embed publicly in that channel. In any other channel the bot sends an ephemeral message with the ID of the configured channel.
- Each post is one embed with these parts:
  - a moss-green accent and the dinosaur's Polish name linked to its Wikimedia Commons file page,
  - a Polish fact,
  - the author and license line `Ilustracja: {author} · {license}` with a link to the license,
  - a bundled image attachment,
  - the footer `Dinuś · Wikimedia Commons`.
- The bot draws facts without repeats until it uses every ready fact. After all ready facts are used, the bot shuffles the deck again. It saves the remaining deck after every draw, so the order continues after a restart.
- The bot uses no privileged Discord intents. It needs only View Channels, Send Messages, Embed Links, and Attach Files.
- At runtime the bot does not download images or call external APIs. It connects only to Discord. A separate manual script imports content.

The upstream list is the dinosaur list at
`https://raw.githubusercontent.com/shultztom/dinosaur-fact-api/refs/heads/main/List%20of%20Dinosaurs.txt`.
The repository does not contain a copy of the upstream list. It stores source names and the project's Polish content.

## Repository layout

```text
assets/dinosaurs/        Bundled JPEG images for ready facts
data/catalog.json        Upstream entries and published facts, validated at startup
data/missing_images.txt  Generated report of entries without images
deploy/                  systemd unit and environment template
scripts/                 Source import, report generation, content check
src/dinus_bot/           Bot code
tests/                   pytest suite
```

## Content model

`data/catalog.json` has one entry per dinosaur from the upstream list. Each entry has one of these statuses.

- `draft` entries come from the upstream list and are not yet prepared.
- `needs_image` entries have the Polish text but no image.
- `excluded` entries are ones the bot will not publish. `excluded_reason` explains why.
- `ready` entries have a display name, Polish fact, image credit, and image file. The bot publishes only `ready` entries.

An entry uses these fields.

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

The content check enforces these rules for images.

- `file` is a relative path under `assets/dinosaurs/`.
- The extension is `.jpg`, `.jpeg`, `.png`, or `.webp`.
- The file exists and is at most 1,048,576 bytes.
- `license_url` and `source_url` are `http(s)` URLs.
- `fact_pl` is at most 600 characters and the credit line is at most 256 characters.

The catalog contains all 756 entries from the upstream list. 30 entries are `ready` for the launch batch; the other 726 are `draft`.

### Content workflow

Run one of these commands to fetch the upstream list and merge it into the catalog.

```bash
.venv/bin/python scripts/import_source.py
.venv/bin/python scripts/import_source.py --source-file /path/to/List\ of\ Dinosaurs.txt
```

The import script keeps existing entries and adds new upstream entries as drafts.

To prepare entries, edit `data/catalog.json` and add the matching image files to `assets/dinosaurs/`. Then regenerate the missing-image report and validate the catalog.

```bash
.venv/bin/python scripts/update_missing_report.py
.venv/bin/python scripts/check_content.py
```

`data/missing_images.txt` is the generated missing-image report. Do not edit it by hand. The report lists `needs_image` and `draft` entries that have no image.

To add more entries, give each entry a Polish display name and verified Polish fact, add an image file, fill in the `image` credit fields, and set `status` to `ready`. Use upstream fact text only as reference because some entries are jokes, outdated, or not dinosaurs. Use `excluded` for non-dinosaurs and `needs_image` when the text is ready but no suitable image exists.

## Local development

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

`.env.example` lists the environment variables for local development. The process reads the environment directly and does not load `.env` files.

```bash
export DISCORD_BOT_TOKEN='your-bot-token'
export DISCORD_GUILD_ID='123456789012345678'
export DISCORD_CHANNEL_ID='123456789012345678'
export DINUS_STATE_DIR="$PWD/.state"
export DINUS_LOG_LEVEL=INFO
```

Run the bot from the repository root.

```bash
.venv/bin/python -m dinus_bot
```

If the working directory is not the repository root, set `DINUS_CONTENT_ROOT=/path/to/repository`.

Run these checks.

```bash
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python scripts/check_content.py
```

At startup the bot validates `data/catalog.json`, its image files, and the missing-image report. It also syncs the `/dinuś` command to the server in `DISCORD_GUILD_ID`.

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Yes | Discord bot token. Do not commit the real token. |
| `DISCORD_GUILD_ID` | Yes | Discord server ID where the bot registers and accepts `/dinuś`. |
| `DISCORD_CHANNEL_ID` | Yes | Dedicated channel ID where `/dinuś` posts. |
| `DINUS_STATE_DIR` | No | Directory for deck state. Defaults to `$XDG_STATE_HOME/dinus-bot` or `~/.local/state/dinus-bot`. |
| `DINUS_LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. Defaults to `INFO`. |
| `DINUS_CONTENT_ROOT` | No | Repository or content directory when the bot starts outside it. Defaults to the current working directory. |

The bot stores deck state in one `deck.json` file in the state directory. It writes the file atomically with mode `0600` after every draw. It does not use a database.

## Discord setup

1. Create an application in the Discord Developer Portal and add a bot user.
2. Copy the bot token into `DISCORD_BOT_TOKEN`.
3. Invite the bot to your server with the `bot` and `applications.commands` scopes and the permissions View Channels, Send Messages, Embed Links, and Attach Files.
4. Enable Developer Mode in Discord, copy the server ID and the channel ID, and set `DISCORD_GUILD_ID` and `DISCORD_CHANNEL_ID`.
5. Do not enable privileged intents. The bot needs none.

The bot registers `/dinuś` for one server and syncs it at startup.

## Raspberry Pi deployment

`deploy/dinus-bot.service` runs the bot as the unprivileged `dinus` system user. The service uses code in `/opt/dinos-bot`, reads credentials from `/etc/dinos-bot/dinus-bot.env`, and keeps deck state in `/var/lib/dinos-bot`. The `StateDirectory=dinus-bot` setting makes systemd create `/var/lib/dinos-bot`.

On the Pi, run these commands from a repository checkout.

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

Check the service status and logs.

```bash
sudo systemctl status dinus-bot.service
sudo journalctl -u dinus-bot.service -f
```

To deploy new content or code, update `/opt/dinos-bot` and restart the service.

```bash
sudo systemctl restart dinus-bot.service
```

The bot keeps deck state in `/var/lib/dinos-bot` across restarts and deployments.
