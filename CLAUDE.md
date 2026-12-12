# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

This is a Discord bot that creates temporary voice channels, written in Python. All nine features in `docs/Features.md` are built, but the bot has not yet been run against a live Discord server. The specification lives in `docs/`, and you should read it before you design anything:

- `docs/Features.md`: the behaviour the bot must have, and the open questions.
- `docs/Architecture.md`: the hexagonal design you must follow.
- `docs/Technology.md`: the stack (Python, discord.py, aiosqlite, SQLite, python-dotenv, pytest).
- `docs/Documents.md`: the user docs required. They are written: `README.md` (at the root), `docs/Configure.md` (Discord setup, permissions, `.env`), `docs/Install.md` (run locally) and `docs/Deploy.md` (systemd service on Ubuntu 20.04.6). Keep them in step when behaviour, settings or permissions change. The invite link in Configure.md encodes the permissions as the integer 281475267185680.

## Commands

The project is managed with **uv**. Python 3.14 is pinned in `.python-version`, and `pyproject.toml` requires `>=3.14`.

```sh
uv sync                                    # create .venv and install dependencies
uv run main.py                             # run the bot (needs a .env file; see .env.example)
uv run pytest                              # run all tests
uv run pytest tests/test_create_channel.py # run one test file
uv run pytest -k "member_leaves"           # run tests whose names match
uv add <pkg>                               # add a runtime dependency
uv add --dev <pkg>                         # add a dev-only dependency
```

No linter or formatter is configured yet.

## Code layout

```
bot/core/domain/                TempChannel entity, business rules (limits, name rules), DomainError types
bot/core/ports/driving/commands/  one ABC per command plus request types: create_channel.py (feature 1),
                                host_controls.py (features 3-9), housekeeping.py (feature 2, reconcile, release_mute)
bot/core/ports/driving/queries/   create_channel.py: FindHostedChannel; host_controls.py: GetHostedChannel,
                                ListGuests, and their read models
bot/core/ports/driven/          ChannelRepository, VoicePlatform (changes + get_channel_state), MutedGuests
bot/core/use_cases/commands/    one folder per command, implementing its port
bot/core/use_cases/queries/     one folder per query, implementing its port
bot/core/use_cases/host_access.py  require_host / require_guest, shared by commands and queries
bot/core/use_cases/empty_channels.py  close_if_empty, shared by CloseEmptyChannel and CreateChannel
bot/adapters/driving/discord/   client.py (event handlers), use_cases.py (UseCases container given to the client)
bot/adapters/driving/discord/ui/  create_channel.py (prompt + popup), host_controls.py (panel, popups,
                                guest picker), messages.py (replies; explain() maps every DomainError to text)
bot/adapters/driven/discord/    voice_platform.py (VoicePlatform)
bot/adapters/driven/sqlite/     channel_repository.py (ChannelRepository), dbscript.sql
bot/adapters/driven/memory/     muted_guests.py (MutedGuests, in memory by the user's choice)
main.py                         composition root: reads .env, build_use_cases() wires everything, starts the client
tests/                          fakes.py + conftest.py (fake driven ports); one test file per feature group;
                                test_host_queries.py for the queries; the SQLite repository against a real file
```

All ports are async ABCs. A new use case is either a command or a query, and needs a driving port in `ports/driving/commands/` or `ports/driving/queries/`, an implementation in `use_cases/commands/<name>/` or `use_cases/queries/<name>/`, a field in `UseCases`, wiring in `main.build_use_cases`, and its `DomainError` types in `domain/errors.py` with a message in `ui/messages.explain`. Driving adapters import only driving ports, request types and read models, never use case classes; only `main.py` imports use case classes.

## Architecture

`docs/Architecture.md` has the full design. These are the rules that are easiest to break:

- **The core stays pure.** `bot/core/` must not import `discord`, `sqlite3` or `aiosqlite`. Test use cases with the fakes in `tests/fakes.py`.
- **Discord is on both sides.** Its event handlers and UI (embeds, buttons, popups) are the only driving adapter, and there is no REST API. The calls the bot makes to Discord go through the `VoicePlatform` port. Keep the event handlers and the `VoicePlatform` implementation in separate modules.
- **The database is behind a port.** `SqliteChannelRepository` implements `ChannelRepository`, and it must be replaceable with a Postgres adapter without changes to the core.
- **Ports are async.** discord.py runs on asyncio, and a blocking database call would stall every other event.
- **Host-only checks live in the use cases.** Each check compares the ID of the member who acted with the host stored in the repository. Every guest can click the control buttons, so a check in the UI alone is not enough.
- **Light CQRS, by the user's choice.** Commands change something and return at most what the reply needs (`CreateChannel` the channel ID, `RenameChannel` the name). Queries never change anything and return read models (frozen dataclasses defined in the query port), not domain entities. No read database, events or command bus. The UI asks a query for what to show (popup defaults, guest lists) instead of reading Discord itself, so those rules live in the core. Keep `ListGuests`'s Unmute rule the same as `UnmuteGuest`'s.
- **`main.py` is the composition root.** It is the only place that reads `.env` and chooses the adapters. The use cases need a `VoicePlatform` that needs the client, so `main.py` creates the client first and then sets `client.use_cases`.
- **Discord owns current channel state** (name, topic, user limit, locked, members). Do not add database columns that copy it. `RenameChannel` deliberately leaves the database's `name` alone.
- **No empty channel may be left behind.** Empty channels are only cleaned up when someone leaves them. `CreateChannel` therefore deletes the new channel, and records its end, whenever a step after creating it fails. Follow the same rule in new use cases.
- **Discord and the database can disagree.** `on_voice_state_update` runs `close_empty_channel` for the channel a member left, `on_guild_channel_delete` runs `end_deleted_channel`, and `on_ready` runs `reconcile`. Each runs through `_log_failure`, so one failing step does not skip the rest.
- **Muted guests live only in memory** (`InMemoryMutedGuests`), by the user's choice. `release_mute` lifts the bot's server mute once a member is in voice outside the channel they were muted in. Do not move this into the database without asking.

## Domain rules (from `docs/Features.md`)

- **Trigger channels:** when a member joins one of the voice channels whose IDs are in `.env` (`TRIGGER_CHANNEL_IDS`, comma-separated, possibly in several servers), the bot posts a "Create channel" button in that channel's text chat. Only that member can use the button, and clicking it opens a popup (modal) for the name and topic. Discord cannot open a modal when someone joins a voice channel, only in reply to an interaction, so the button is required. The prompt is deleted when the member leaves the trigger channel, including when the bot moves them into their new channel.
- **Creation:** the bot creates the channel with that name, a user limit of **5**, and the category and permission overwrites of the category of the trigger channel the member asked from (the popup passes `interaction.channel_id`; `CreateChannel` checks it is a trigger channel and the member is in it). It then moves the member in and makes them its **host**. Voice channels have no topic, so the topic is set as the channel's **status** (at most 500 characters).
- **One channel per host** (the user's decision): `CreateChannel` raises `AlreadyHostsChannel` while the member hosts an open channel that still has people in it; the `FindHostedChannel` query lets the Create channel button refuse before the popup. A hosted channel that is empty or gone is closed instead (`close_if_empty`), so a stale row never blocks anyone. The rule applies across servers.
- **Automatic deletion:** the channel is deleted, and its end recorded, as soon as its last member (bots included) leaves.
- **Host controls:** the bot posts a control panel in each new channel. Only the host may use it to rename the channel, change its user limit (0-99, 0 = none), kick guests (disconnect only), lock or unlock the channel, and mute or unmute guests. The host stays the host even after leaving; what should happen then is an open question.
- **Locking** denies Connect to @everyone and to every role with its own overwrite in the channel, and allows it to the host. **Unlocking** sets Connect back to the category's value for each of them.
- **Muting** is a server mute. Unmute only lifts mutes the bot applied in that channel, so a host cannot undo a moderator's mute.
- **Open questions:** `docs/Features.md` lists the questions that are not settled yet, such as what happens when the host leaves. Ask the user instead of guessing.

## discord.py details that matter here

- `Guild.create_voice_channel` always sends an empty permission overwrite list, so a new channel does not inherit its category's permissions. `DiscordVoicePlatform` passes the category's overwrites explicitly; keep it that way, or channels in private categories become public.
- The Create channel button is a `DynamicItem` whose custom ID carries the member's ID (`tempvoice:create:<id>`). It is registered in `setup_hook`, so buttons posted before a restart keep working.
- The control panel is a persistent view (`HostControlsView`, fixed custom IDs `tempvoice:<action>`) registered once in `setup_hook`, and its buttons act on `interaction.channel_id`. `post_control_panel` stops the copy it sends, so discord.py does not keep one view in memory per panel.
- The client is created with `max_ratelimit_timeout=30` (the smallest discord.py allows). A request that would wait longer, such as a third rename within 10 minutes, raises `discord.RateLimited`, which `DiscordVoicePlatform` turns into `TryAgainLater`.
- Discord only lets a bot mute, unmute, move or disconnect members who are in voice, and answers error code 40032 otherwise.
- On Python 3.14, `discord.utils.escape_markdown` triggers a `DeprecationWarning` from inside discord.py (`re.sub` with a positional `count`). It is harmless.
- Put `TextInput`s in a modal inside `discord.ui.Label`. A `TextInput`'s own `label` is deprecated since discord.py 2.6.
- The client only uses the `guilds` and `voice_states` intents, neither of them privileged. discord.py caches every member who is in a voice channel, so `guild.get_member` returning `None` means the member is not connected to voice.

## Database schema

The schema is in `bot/adapters/driven/sqlite/dbscript.sql`, and `SqliteChannelRepository.open` runs it on every start-up. It has one table, `temp_channels`, with one row per channel the bot created. The row holds the channel's host, its start and end times, the name and topic it was created with, and the ID of the message with the control buttons. That last column (`control_message_id`) is not filled in yet, because the persistent panel works without it. The script uses `IF NOT EXISTS` throughout, so running it again is harmless. It sticks to SQL that Postgres also accepts, for the planned Postgres adapter.

Rows are kept after the channel is deleted: closing a channel sets `ended_at` with `CURRENT_TIMESTAMP` and does not delete the row. Any query for current channels must filter on `ended_at IS NULL`.

A partial unique index on `host_id WHERE ended_at IS NULL` enforces one open channel per host in the database too. It was made unique before any database existed; changing an index in `dbscript.sql` does not alter an existing database, because of `IF NOT EXISTS`.

The user decided not to record muted guests in the database, so do not add a table for them.

## Configuration and deployment

- Settings come from `.env` (ignored by git): `DISCORD_TOKEN`, `TRIGGER_CHANNEL_IDS` (comma-separated; parsed by `main.parse_channel_ids`), and optionally `DATABASE_PATH` (default `bot.db`). `.env.example` documents them.
- The bot needs these permissions: View Channels, Send Messages and Embed Links (in the trigger channels and the channels it creates); Manage Channels, Manage Roles (to edit channel permissions when locking), Move Members (to move and kick), Mute Members, Connect and Set Voice Channel Status. Discord only lets the bot set permission overwrites for permissions it holds itself, so a category with custom overwrites may need more.
- The deployment target is **Ubuntu 20.04.6 LTS** (see `docs/Documents.md`). Ubuntu 20.04's system Python is 3.8, much older than the 3.14 this project requires, so the deployment instructions should provision Python through uv (`uv python install`) and not through apt.
