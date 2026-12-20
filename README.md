# Dinuś

Dinuś started of as a small Discord bot that tells each user which dinosaur they are today and posts a matching Polish fact with a bundled Wikimedia Commons image. Now it is slowly being expanded. A separate `/gun` feature tells each user which Valorant weapon skin they are today, with a release date and a bundled weapon render. It runs on a Raspberry Pi in a Docker container.

## Quick start

Local development:

```bash
make install
cp .env.example .env
make run
```

Raspberry Pi deployment:

```bash
make docker-env
editor deploy/docker.env
make docker-deploy
```

Use `/dinuś` in the configured dedicated channel. Use `/gun` in the separate channel configured by `DISCORD_SKIN_CHANNEL_ID`. Each user can use each command up to the configured daily limit per calendar date (once by default; set `DINUS_DAILY_LIMIT`).

## Discord permissions

Give the bot View Channels, Send Messages, Embed Links, and Attach Files permissions. It uses no privileged intents.

See [AGENTS.md](AGENTS.md) for behavior, content model, configuration, development, and deployment details.
