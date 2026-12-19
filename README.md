# Dinuś

Dinuś is a small Discord bot that tells each user which dinosaur they are today and posts a matching Polish fact with an image from Wikimedia Commons. It runs on a Raspberry Pi in a Docker container. At runtime it uses only bundled content.

## What it does

- Adds one server slash command, `/dinuś`.
- `/dinuś` works only in the configured server and dedicated channel, suggested name `#jakim-dinozaurem-jestem` (or the playful `#jakim-dinusiem-jestem`). The bot posts the embed publicly in that channel. In any other channel the bot sends an ephemeral message with the ID of the configured channel that disappears after 5 seconds.
- Each user can draw once per calendar date, not once per 24 hours. A repeat command that day gets an ephemeral reply with the assigned dinosaur. The date uses `DINUS_TIMEZONE`, which defaults to `Europe/Warsaw`.
- The bot draws facts from a persistent no-repeat deck, so published facts do not repeat until every ready fact is used.
- Each post is one embed with these parts:
  - a moss-green accent and the title `**<dinozaur>** to Twój dinozaur na dziś!!` linked to its Wikimedia Commons file page,
  - a Polish fact with the dinosaur name in bold,
  - a `Podstawowe dane` field with time period, length, optional height, weight, and diet in Polish,
  - a bundled image attachment.
- The bot draws facts without repeats until it uses every ready fact. After all ready facts are used, the bot shuffles the deck again. It saves the remaining deck after every draw, so the order continues after a restart. Daily claims are also saved, so a restart does not allow another daily draw.
- The bot uses no privileged Discord intents. It needs only View Channels, Send Messages, Embed Links, and Attach Files.
- At runtime the bot does not download images or call external APIs. It connects only to Discord. A separate manual script imports content.

The upstream list is the dinosaur list at
`https://raw.githubusercontent.com/shultztom/dinosaur-fact-api/refs/heads/main/List%20of%20Dinosaurs.txt`.
The repository does not contain a copy of the upstream list. It stores source names and the project's Polish content.

## Repository layout

```text
Dockerfile              Container image build
assets/dinosaurs/        Bundled JPEG images for ready facts
data/catalog.json        Upstream entries and published facts, validated at startup
data/missing_images.txt  Generated report of entries without images
deploy/                  Docker environment template
scripts/                 Source import, report generation, content check
src/dinus_bot/           Bot code
tests/                   pytest suite
```

## Content model

`data/catalog.json` has one entry per dinosaur from the upstream list. Each entry has one of these statuses.

- `draft` entries come from the upstream list and are not yet prepared.
- `needs_image` entries have the Polish text but no image.
- `excluded` entries are ones the bot will not publish. `excluded_reason` explains why.
- `ready` entries have a display name, Polish fact, basic data, image credit, and image file. The bot publishes only `ready` entries.

An entry uses these fields.

```json
{
  "id": "tyrannosaurus-rex",
  "source_name": "Tyrannosaurus Rex",
  "status": "ready",
  "display_name": "Tyranozaur",
  "fact_pl": "Polski fakt o dinozaurze.",
  "basic_data": {
    "time": "69,4-66 mln lat temu",
    "length": "12,3-13 m",
    "height": "3,7-4 m (w biodrach)",
    "weight": "ok. 8,8 t",
    "diet": "mięso"
  },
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

`basic_data` holds short Polish strings for the `Podstawowe dane` section. Values come from English Wikipedia during content preparation and stay in the catalog, so the bot makes no external requests at runtime.

The content check enforces these rules for images.

- `file` is a relative path under `assets/dinosaurs/`.
- The extension is `.jpg`, `.jpeg`, `.png`, or `.webp`.
- The file exists and is at most 1,048,576 bytes.
- `license_url` and `source_url` are `http(s)` URLs.
- `fact_pl` is at most 600 characters and the credit line is at most 256 characters.

It also enforces these rules for basic data.

- `ready` entries require `basic_data` with `time`, `length`, `height`, `weight`, and `diet`.
- `time`, `length`, `weight`, and `diet` are non-empty strings. `height` is a non-empty string or `null`.
- Each basic-data value is at most 120 characters.
- Other statuses must have `basic_data` set to `null`.

The catalog contains all 756 entries from the upstream list. 75 entries are `ready`; the other 681 are `draft`.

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

To add more entries, give each entry a Polish display name and verified Polish fact, fill in `basic_data` from English Wikipedia, add an image file, fill in the `image` credit fields, and set `status` to `ready`. Use `null` for `height` when the source has no reliable height. Use upstream fact text only as reference because some entries are jokes, outdated, or not dinosaurs. Use `excluded` for non-dinosaurs and `needs_image` when the text is ready but no suitable image exists.

## Local development

Python 3.11 or newer is required. Create a virtual environment and install the bot and development tools.

```bash
make install
```

For local development, copy `.env.example` to `.env` and fill in the values. The bot reads the process environment directly and does not load `.env` files itself. `make run` loads `.env` for the bot process.

```bash
cp .env.example .env
make run
```

If you start the bot directly, load `.env` into the current shell first.

```bash
set -a
source .env
set +a
.venv/bin/python -m dinus_bot
```

Run all checks.

```bash
make check
```

Run individual checks with `make test`, `make lint`, `make format-check`, and `make content`. Run `make format` to format code. Run `make import-source` or `make missing-report` for content updates. Run `make reset-state` to delete the local `deck.json` and `daily.json` while the local bot is stopped. Run `make help` to list all targets.

At startup the bot validates `data/catalog.json`, its image files, and the missing-image report. It also syncs the `/dinuś` command to the server in `DISCORD_GUILD_ID`.

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Yes | Discord bot token from the Bot tab. Do not commit the real token. |
| `DISCORD_GUILD_ID` | Yes | Discord server ID where the bot registers and accepts `/dinuś`. |
| `DISCORD_CHANNEL_ID` | Yes | Dedicated channel ID where `/dinuś` posts, suggested name `#jakim-dinozaurem-jestem`. |
| `DINUS_STATE_DIR` | No | Directory for deck and daily claim state. Defaults to `$XDG_STATE_HOME/dinus-bot` or `~/.local/state/dinus-bot`. |
| `DINUS_LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. Defaults to `INFO`. |
| `DINUS_TIMEZONE` | No | IANA timezone that defines the calendar date for `/dinuś`. Defaults to `Europe/Warsaw`. |
| `DINUS_CONTENT_ROOT` | No | Repository or content directory when the bot starts outside it. Defaults to the current working directory. |

The bot stores deck state in `deck.json` and daily claims in `daily.json` in the state directory. It writes each file atomically with mode `0600` after every draw or claim, and keeps only the active date in `daily.json`. It does not use a database.

## Discord setup

1. Create an application in the Discord Developer Portal and add a bot user.
2. Copy the bot token from the Bot tab into `DISCORD_BOT_TOKEN`. Click Reset Token if you need a new copy. The OAuth2 client secret is a different value.
3. Invite the bot to your server with the `bot` and `applications.commands` scopes and the permissions View Channels, Send Messages, Embed Links, and Attach Files.
4. Enable Developer Mode in Discord, copy the server ID and the channel ID, and set `DISCORD_GUILD_ID` and `DISCORD_CHANNEL_ID`. Use a channel named `#jakim-dinozaurem-jestem` or `#jakim-dinusiem-jestem`. Leave `DINUS_TIMEZONE` unset for `Europe/Warsaw` or set another IANA timezone.
5. Do not enable privileged intents. The bot needs none.

The bot registers `/dinuś` for one server and syncs it at startup.

## Raspberry Pi deployment

The `Dockerfile` builds a container image with the bot, `data/catalog.json`, and `assets/dinosaurs`. The container runs as the unprivileged `dinus` user and keeps deck and daily claim state in `/state`.

On the Pi, install Docker and GNU Make, then run these commands from a repository checkout.

```bash
make docker-env
editor deploy/docker.env
make docker-deploy
```

`make docker-deploy` builds the image and replaces the `dinus-bot` container with the new one. Check the container status and logs with `make docker-ps` and `make docker-logs`.

To deploy new code or content, run `make docker-deploy` again. The `dinus-state` volume keeps the deck and daily claim state across replacements. To clear that state and redeploy a fresh container, run `make docker-reset-state`. Run `make docker-down` to stop and remove the container.

To change the image name, container name, environment file, state volume, or Docker command, pass Make variables such as `make docker-deploy IMAGE=my-dinus-bot`.
