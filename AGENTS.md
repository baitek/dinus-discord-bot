# AGENTS.md

This file documents how Dinuś works, its content model, configuration, local development, and deployment. Update it when behavior, schema, configuration, or deployment changes. `README.md` is the short overview.

Dinuś started of as a small Discord bot that tells each user which dinosaur they are today and posts a matching Polish fact with a bundled Wikimedia Commons image. Now it is slowly being expanded. A separate `/gun` feature tells each user which Valorant weapon skin they are today, with a release date and a bundled weapon render. It runs on a Raspberry Pi in a Docker container. At runtime it uses only bundled content.

## What it does

### Dinosaur feature

- Adds one server slash command, `/dinuś`, implemented in an isolated `dinus_bot.dinosaurs` package.
- `/dinuś` works only in the configured server and dedicated channel. The bot posts the embed publicly in that channel. In any other channel the bot sends an ephemeral message with the ID of the configured channel that disappears after 5 seconds.
- Each user can draw up to the configured daily limit per calendar date (`DINUS_DAILY_LIMIT`, default `1`), not once per 24 hours. A command after the limit gets an ephemeral reply with the assigned dinosaur(s), using the identity text for one dinosaur. The date uses `DINUS_TIMEZONE`, which defaults to `Europe/Warsaw`.
- The bot draws facts from a persistent no-repeat deck, so published facts do not repeat until every ready fact is used.
- Each post is one embed with these parts:
  - a moss-green accent and the title `Dzisiaj jesteś **<dinozaur w narzędniku>**!!` linked to its Wikimedia Commons file page; declension is simplified: names ending in `-zaur` become `-zaurem`, names ending in `-a` become `-ą`, names ending in `-k` become `-kiem`, names ending in `-i` become `-im`, names ending in `-u`, `-o`, `-e`, or `-y` stay unchanged, and other names take `-em`,
  - a Polish fact with the dinosaur name in bold,
  - a `Podstawowe dane` field with time period, length, optional height, weight, and diet in Polish,
  - a bundled image attachment.
- The bot draws facts without repeats until it uses every ready fact. After all ready facts are used, the bot shuffles the deck again. It saves the remaining deck after every draw, so the order continues after a restart. Daily claims are also saved, so a restart does not allow another daily draw beyond the limit.

The upstream list is the dinosaur list at
`https://raw.githubusercontent.com/shultztom/dinosaur-fact-api/refs/heads/main/List%20of%20Dinosaurs.txt`.
The repository does not contain a copy of the upstream list. It stores source names and the project's Polish content.

### Valorant skin feature

- Adds a second server slash command, `/gun`, registered on the same Discord command tree but implemented in an isolated `dinus_bot.skins` package.
- `/gun` works only in the configured server and the dedicated channel in `DISCORD_SKIN_CHANNEL_ID`. It rejects other channels and guilds with an ephemeral message that names the configured channel and disappears after 5 seconds.
- Each user can draw up to the configured daily limit per calendar date using the same `DINUS_TIMEZONE` (`DINUS_DAILY_LIMIT`, default `1`). A command after the limit gets an ephemeral reply with the assigned skin(s).
- Skins use their own persistent no-repeat deck and daily claims in `skin_deck.json` and `skin_daily.json`. Dino state files are never touched.
- Each successful post is a link-free message with a Valorant-red embed showing `Dzisiaj jesteś **<Weapon> <skin name>**!!`, a bundled full-weapon render, and the `Data wydania: <date>` line in the embed footer under the picture. Only the `Data wydania:` label is bold; because Discord footers do not render Markdown, the label uses Unicode bold characters. Weapon models are hardcoded in capitalized Polish instrumental forms, for example `Vandalem`, `Phantomem`, `Stingerem`, `Spectrą`, and `Buckym`. There is no title URL, source link, or footer link.
- Dates are stored as ISO dates and displayed in Polish, for example `2024-03-05` becomes `5 marca 2024`. A missing date displays as `brak danych`. The edition remains in the catalog but is not shown in the post.
- A command after the daily limit gets an ephemeral reply with the same `Dzisiaj jesteś **<Weapon> <skin name>**!!` text for one skin, or all assigned skins when the limit is higher.

At runtime the bot does not download images or call external APIs. It connects only to Discord. Content preparation scripts and manual edits supply both features.

## Repository layout

```text
Dockerfile              Container image build
assets/dinosaurs/        Bundled JPEG images for ready dinosaur facts
assets/skins/            Bundled PNG full-weapon renders for Valorant skins
data/catalog.json        Upstream dinosaur entries and published facts
data/missing_images.txt  Generated report of dinosaur entries without images
data/skins/catalog.json  Valorant skin entries with dates, editions, and images
deploy/                  Docker environment template
scripts/                 Source import, content checks, and report generation
src/dinus_bot/            Shared package entry point wiring both features
src/dinus_bot/dinosaurs/  Isolated dinosaur feature
src/dinus_bot/skins/      Isolated Valorant skin feature
tests/                   pytest suite
```

## Dinosaur content model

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

The catalog contains all 756 entries from the upstream list. 105 entries are `ready`; the other 651 are `draft`.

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

## Valorant skin content model

`data/skins/catalog.json` is independent of the dinosaur catalog. Every listed skin is drawable and must have a bundled image. An entry uses these fields.

```json
{
  "id": "primordium-vandal",
  "display_name": "Primordium Vandal",
  "release_date": "2024-03-05",
  "edition": "Exclusive",
  "image": {
    "file": "assets/skins/primordium-vandal.png",
    "source_url": "https://media.valorant-api.com/weaponskinchromas/12702ab7-4194-2ec1-ff26-6084b0c640fc/fullrender.png"
  }
}
```

The catalog has a top-level `release_dates_source_url` and a `schema_version` of `1`. The curated catalog contains 479 skins. Release dates come from public skin references during content preparation; images are full-weapon renders downloaded from `valorant-api.com` during preparation. The bot makes no external requests for skins at runtime.

The skin content check enforces these rules.

- `id` is lowercase kebab-case and unique.
- `display_name` is a non-empty string of at most 120 characters.
- `release_date` is an ISO `YYYY-MM-DD` date or `null`.
- `edition` is a non-empty string of at most 80 characters or `null`.
- Missing dates are allowed and display as `brak danych`. Missing editions are also allowed and remain in the catalog, but the edition is not shown in the post.
- `image.file` is a relative path under `assets/skins/` with extension `.jpg`, `.jpeg`, `.png`, or `.webp`.
- The image exists, is non-empty, and is at most 1,048,576 bytes.
- `image.source_url` is an `http(s)` URL.
- The catalog must contain at least one entry.

Validate it with `make skins-content` or `.venv/bin/python scripts/check_skins.py`. To add a skin, download its weapon render into `assets/skins/`, add its complete entry to `data/skins/catalog.json`, and rerun the check.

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

Run individual checks with `make test`, `make lint`, `make format-check`, `make content`, and `make skins-content`. Run `make format` to format code. Run `make import-source` or `make missing-report` for dinosaur content updates. Run `make reset-state` to delete the local `deck.json`, `daily.json`, `skin_deck.json`, and `skin_daily.json` while the local bot is stopped. Run `make help` to list all targets.

At startup the bot validates both catalogs, their image files, and the dinosaur missing-image report. It also syncs `/dinuś` and `/gun` to the server in `DISCORD_GUILD_ID`.

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Yes | Discord bot token from the Bot tab. Do not commit the real token. |
| `DISCORD_GUILD_ID` | Yes | Discord server ID where the bot registers and accepts `/dinuś` and `/gun`. |
| `DISCORD_DINUS_CHANNEL_ID` | Yes | Dedicated channel ID where `/dinuś` posts. |
| `DISCORD_SKIN_CHANNEL_ID` | Yes | Dedicated channel ID where `/gun` posts. It must differ from `DISCORD_DINUS_CHANNEL_ID`. |
| `DINUS_STATE_DIR` | No | Directory for both features' deck and daily claim state. Defaults to `$XDG_STATE_HOME/dinus-bot` or `~/.local/state/dinus-bot`. |
| `DINUS_LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. Defaults to `INFO`. |
| `DINUS_DAILY_LIMIT` | No | Maximum draws per user per calendar day for each command independently. Positive integer. Defaults to `1`. |
| `DINUS_TIMEZONE` | No | IANA timezone that defines the calendar date for `/dinuś` and `/gun`. Defaults to `Europe/Warsaw`. |
| `DINUS_CONTENT_ROOT` | No | Repository or content directory when the bot starts outside it. Defaults to the current working directory. |

The bot stores dinosaur deck state in `deck.json` and daily claims in `daily.json`; the skin feature stores its independent deck in `skin_deck.json` and daily claims in `skin_daily.json`. Daily claims store an ordered list of assigned IDs per user for the active date; the legacy single-claim format is upgraded on the next save. It writes each file atomically with mode `0600` after every draw or claim, and keeps only the active date in each daily file. It does not use a database.

## Discord setup

1. Create an application in the Discord Developer Portal and add a bot user.
2. Copy the bot token from the Bot tab into `DISCORD_BOT_TOKEN`. Click Reset Token if you need a new copy. The OAuth2 client secret is a different value.
3. Invite the bot to your server with the `bot` and `applications.commands` scopes.
4. Enable Developer Mode in Discord, copy the server ID and the two dedicated channel IDs, and set `DISCORD_GUILD_ID`, `DISCORD_DINUS_CHANNEL_ID`, and `DISCORD_SKIN_CHANNEL_ID`. Leave `DINUS_TIMEZONE` unset for `Europe/Warsaw` or set another IANA timezone.
The bot registers `/dinuś` and `/gun` for one server and syncs them at startup. Configure `DISCORD_SKIN_CHANNEL_ID` as a channel different from `DISCORD_DINUS_CHANNEL_ID`; startup fails if they are equal.

## Raspberry Pi deployment

The `Dockerfile` builds a container image with the bot, both data catalogs, and both image asset directories. The container runs as the unprivileged `dinus` user and keeps both features' deck and daily claim state in `/state`.

On the Pi, install Docker and GNU Make, then run these commands from a repository checkout.

```bash
make docker-env
editor deploy/docker.env
make docker-deploy
```

`make docker-deploy` builds the image and replaces the `dinus-bot` container with the new one. Check the container status and logs with `make docker-ps` and `make docker-logs`.

To deploy new code or content, run `make docker-deploy` again. The `dinus-state` volume keeps both features' deck and daily claim state across replacements. To clear that state and redeploy a fresh container, run `make docker-reset-state`. Run `make docker-down` to stop and remove the container.

To change the image name, container name, environment file, state volume, or Docker command, pass Make variables such as `make docker-deploy IMAGE=my-dinus-bot`.
