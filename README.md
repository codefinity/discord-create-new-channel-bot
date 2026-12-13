# Temporary voice channel bot for Discord

This Discord bot lets members create their own voice channels when they need them. A member joins a "create" voice channel, and the bot creates a channel for them, moves them into it and makes them its host. The member then picks the channel's name and topic in a popup. The host controls the channel with a panel of buttons, and the bot deletes the channel when the last person leaves.

## How it works

1. A member joins a **trigger channel**, one of the voice channels you choose. The bot creates a voice channel called "🏠<their name>'s Room" in that trigger channel's category, with the category's permissions and a user limit of 5. It moves the member into the channel and makes them its host.
2. In the new channel's text chat, the bot posts a reminder to report bugs, with a link to your bug report channel if you set one. Then it posts a message that asks the host to name the channel, with a countdown: the host has **2 minutes**. A bar of coloured squares shrinks and turns from green to yellow to red, next to the time left, redrawn every 5 seconds.
3. The host clicks **Change name and topic**. A popup asks for the channel's name and topic, both required, and the bot applies them when the host clicks **Submit**. The bot puts 🏠 in front of every room's name, including the one the host chooses. Voice channels have no topic, so the bot shows the topic as the channel's status, under its name. The bot then replaces the message with a control panel.
4. Instead, the host can click **End Room** on that message to delete the channel straight away.
5. If the host hasn't submitted the popup when the 2 minutes are up, the bot deletes the channel, and everyone in it is disconnected.
6. When everyone has left, the bot deletes the channel.

You can have several trigger channels, for example one per category, or one in each server the bot is in. Each one creates channels in its own category.

## Host controls

Everyone in the channel can see the control panel, but only the host can use it. Anyone else who clicks a button gets a refusal that only they can see.

| Button | What it does |
|---|---|
| Rename | Opens a popup with the current name filled in, without the 🏠, which the bot adds back. Discord allows only two renames every 10 minutes. After that, the bot tells the host how long to wait. |
| Set limit | Sets how many people can be in the channel, from 0 to 99. 0 means no limit. The limit counts everyone, the host included. |
| Lock | Stops anyone new from joining, except the host. People already in the channel can stay. |
| Unlock | Lets anyone who could join before the lock join again. |
| Kick | Disconnects a guest the host chooses. They can rejoin unless the channel is locked. |
| Mute | Server-mutes a guest the host chooses. The mute is lifted when the guest moves to a different voice channel, or the next time they join voice after disconnecting. |
| Unmute | Lifts a mute that the host applied with the panel. Only those guests are listed, so the host can't undo a mute applied by a moderator. |
| End Room | Deletes the channel straight away, which disconnects everyone in it. There is no confirmation. |

## Limitations

- The bot keeps mutes in memory only, so a restart forgets them. A guest who is muted when the bot restarts stays server-muted until a moderator unmutes them.
- Discord limits how many channels a bot can create in each server in about a day, to a few thousand. If a server ever reaches it, members who join a trigger channel are told when they can try again.
- The bot also keeps the 2-minute countdowns in memory. If it restarts during a countdown, it keeps that channel, even if the host never names it.
- A member can host only one channel at a time. If they leave their channel while others stay in it, they can't create a new one until it ends. If they join a trigger channel meanwhile, the bot tells them so in its text chat.
- The host sets the topic when naming the channel. Afterwards, Rename changes only the name.
- The host stays the host even after leaving. Nobody else can use the controls.
- If the bot is offline when a channel empties, it deletes the channel when it starts again.

## What the bot stores

The bot keeps a small SQLite database with one row for each channel it created. Each row holds the channel's ID, the server's ID, the host's user ID, the name the channel was created with (such as "🏠Nikhil's Room"), and when the channel started and ended. Rows are kept after their channel ends. The bot does not store messages, mutes, or which guests were in a channel.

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
