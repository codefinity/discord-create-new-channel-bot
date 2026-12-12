# Temporary voice channel bot for Discord

This Discord bot lets members create their own voice channels when they need them. A member joins a "create" voice channel and picks a name and topic. The bot then creates the channel, moves the member into it and makes them its host. The host controls the channel with a panel of buttons, and the bot deletes the channel when the last person leaves.

## How it works

1. A member joins a **trigger channel**, one of the voice channels you choose. The bot posts a **Create channel** button in that channel's text chat. Only that member can use the button.
2. The member clicks the button. A popup asks for the channel's name and topic.
3. The bot creates the voice channel in that trigger channel's category, with the category's permissions and a user limit of 5. Voice channels have no topic, so the bot shows the topic as the channel's status, under its name. The bot moves the member into the channel and makes them its host.
4. The bot posts a control panel in the new channel's text chat.
5. When everyone has left, the bot deletes the channel.

You can have several trigger channels, for example one per category, or one in each server the bot is in. Each one creates channels in its own category.

## Host controls

Everyone in the channel can see the control panel, but only the host can use it. Anyone else who clicks a button gets a refusal that only they can see.

| Button | What it does |
|---|---|
| Rename | Opens a popup with the current name filled in. Discord allows only two renames every 10 minutes. After that, the bot tells the host how long to wait. |
| Set limit | Sets how many people can be in the channel, from 0 to 99. 0 means no limit. The limit counts everyone, the host included. |
| Lock | Stops anyone new from joining, except the host. People already in the channel can stay. |
| Unlock | Lets anyone who could join before the lock join again. |
| Kick | Disconnects a guest the host chooses. They can rejoin unless the channel is locked. |
| Mute | Server-mutes a guest the host chooses. The mute is lifted when the guest moves to a different voice channel, or the next time they join voice after disconnecting. |
| Unmute | Lifts a mute that the host applied with the panel. Only those guests are listed, so the host can't undo a mute applied by a moderator. |

## Limitations

- The bot keeps mutes in memory only, so a restart forgets them. A guest who is muted when the bot restarts stays server-muted until a moderator unmutes them.
- A member can host only one channel at a time. If they leave their channel while others stay in it, they can't create a new one until it ends.
- The host stays the host even after leaving. Nobody else can use the controls.
- If the bot is offline when a channel empties, it deletes the channel when it starts again.

## What the bot stores

The bot keeps a small SQLite database with one row for each channel it created. Each row holds the channel's ID, the server's ID, the host's user ID, the name and topic the channel was created with, and when the channel started and ended. Rows are kept after their channel ends. The bot does not store messages, mutes, or which guests were in a channel.

## Getting started

1. [Configure](docs/Configure.md): create the bot in Discord, invite it to your server, set up the trigger channels and fill in the `.env` file.
2. [Install](docs/Install.md): install the bot on your own computer and run it there.
3. [Deploy](docs/Deploy.md): run the bot as a service on an Ubuntu 20.04.6 LTS server.

## Development

The project uses [uv](https://docs.astral.sh/uv/) and Python 3.14.

```sh
uv sync          # install Python 3.14 if needed, and the dependencies
uv run pytest    # run the tests (they don't connect to Discord)
uv run main.py   # run the bot (needs a .env file)
```

These documents describe the design:

- [Features](docs/Features.md): what the bot does, and the questions still open.
- [Architecture](docs/Architecture.md): the hexagonal design that the code follows.
- [Technology](docs/Technology.md): the libraries and tools used.
