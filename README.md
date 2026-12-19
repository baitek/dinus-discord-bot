# Dinuś

Dinuś is a small Discord bot that tells each user which dinosaur they are today and posts a matching Polish fact with a bundled Wikimedia Commons image. It runs on a Raspberry Pi in a Docker container.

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

Use `/dinuś` in the configured dedicated channel. Each user can use it once per calendar date.

## Discord permissions

Give the bot View Channels, Send Messages, Embed Links, and Attach Files permissions. It uses no privileged intents.

See [AGENTS.md](AGENTS.md) for behavior, content model, configuration, development, and deployment details.
