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
bot/core/ports/driving/commands/  one ABC per command plus request types: create_channel.py (feature 1:
                                CreateChannel, SetNameAndTopic, CloseChannel),
                                host_controls.py (features 3-9), housekeeping.py (feature 2, close_unnamed_channel, reconcile, release_mute)
bot/core/ports/driving/queries/   host_controls.py: GetHostedChannel, ListGuests, and their read models
bot/core/ports/driven/          ChannelRepository, VoicePlatform (changes + get_channel_state), MutedGuests,
                                UnnamedChannels
bot/core/use_cases/commands/    one folder per command, implementing its port
bot/core/use_cases/queries/     one folder per query, implementing its port
bot/core/use_cases/host_access.py  require_host / require_guest, shared by commands and queries
bot/core/use_cases/empty_channels.py  close_if_empty, shared by CloseEmptyChannel and CreateChannel
bot/adapters/driving/discord/   client.py (event handlers), use_cases.py (UseCases container given to the client)
bot/adapters/driving/discord/ui/  create_channel.py (naming prompt + popup), host_controls.py (panel, popups,
                                guest picker), messages.py (replies; explain() maps every DomainError to text)
bot/adapters/driven/discord/    voice_platform.py (VoicePlatform)
bot/adapters/driven/sqlite/     channel_repository.py (ChannelRepository), dbscript.sql
bot/adapters/driven/memory/     muted_guests.py (MutedGuests, in memory by the user's choice),
                                unnamed_channels.py (UnnamedChannels, in memory like it)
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
- **Light CQRS, by the user's choice.** Commands change something and return at most what the reply needs (`CreateChannel` the channel ID, `SetNameAndTopic` and `RenameChannel` the name). Queries never change anything and return read models (frozen dataclasses defined in the query port), not domain entities. No read database, events or command bus. The UI asks a query for what to show (popup defaults, guest lists) instead of reading Discord itself, so those rules live in the core. Keep `ListGuests`'s Unmute rule the same as `UnmuteGuest`'s.
- **`main.py` is the composition root.** It is the only place that reads `.env` and chooses the adapters. The use cases need a `VoicePlatform` that needs the client, so `main.py` creates the client first and then sets `client.use_cases`.
- **Discord owns current channel state** (name, topic, user limit, locked, members). Do not add database columns that copy it. `RenameChannel` and `SetNameAndTopic` deliberately leave the database's `name` alone.
- **No empty channel may be left behind.** Empty channels are only cleaned up when someone leaves them. `CreateChannel` therefore deletes the new channel, and records its end, whenever a step after creating it fails. Follow the same rule in new use cases.
- **Discord and the database can disagree.** `on_voice_state_update` runs `close_empty_channel` for the channel a member left, `on_guild_channel_delete` runs `end_deleted_channel`, and `on_ready` runs `reconcile`. Each runs through `_log_failure`, so one failing step does not skip the rest.
- **Muted guests live only in memory** (`InMemoryMutedGuests`), by the user's choice. `release_mute` lifts the bot's server mute once a member is in voice outside the channel they were muted in. Channels waiting for a name (`InMemoryUnnamedChannels`) follow the same choice. Do not move either into the database without asking.

## Domain rules (from `docs/Features.md`)

- **Trigger channels:** when a member joins one of the voice channels whose IDs are in `.env` (`TRIGGER_CHANNEL_IDS`, comma-separated, possibly in several servers), `on_voice_state_update` runs `CreateChannel` straight away. There is no button before the channel exists (the user's choice).
- **Creation:** the bot creates the channel with a temporary name (`temporary_name`: "🏠<display name>'s Room", the user's choice), with a user limit of **5**, and the category and permission overwrites of the category of the trigger channel they joined (`CreateChannel` checks it is a trigger channel and the member is in it). It then moves the member in and makes them its **host**.
- **Bug report reminder:** just before the naming prompt, the client posts a card (embed, description only) saying "In case you find any bugs in the bots, please report it in the <#id> channel." (the user's wording; the mention is a clickable link), where the ID is `BUG_REPORT_CHANNEL_ID`. It is left out when that is unset, when the bot can't see the channel, or when the channel is in another server (`_post_bug_report_reminder`). A failure to post it is only logged.
- **Room icon** (the user's choice): every name the bot sets starts with `ROOM_ICON` (🏠), so members can tell these rooms from the server's own channels. `temporary_name` adds it, and `room_name` (used by `SetNameAndTopic` and `RenameChannel`) validates the part the host typed and puts it in front, dropping an icon the host typed. The host's part may be 1 to `NAME_MAX_LENGTH` (98) characters: the icon is 2 in UTF-16, and Discord may count that way. `GetHostedChannel` returns the name without the icon (`without_icon`), so the Rename popup does not show it. Channels named before the icon existed have none until they are renamed.
- **Naming:** after creating the channel, the client posts a naming prompt in the channel's text chat. The prompt mentions the host and has a "Change name and topic" button, which opens a popup (modal) for the name and topic. Discord cannot open a modal when someone joins a voice channel, only in reply to an interaction, so the button is required. `SetNameAndTopic` (host only) renames the channel only if the name changed, so it does not spend one of the two renames Discord allows every 10 minutes, and then sets the topic as the channel's **status**. Both fields start empty and are required (the user's choice): `clean_topic` refuses a blank topic or one over 500 characters with `InvalidTopic`, so a topic of only spaces, which Discord's `required` lets through, is refused too. The prompt's red "End Room" button (`tempvoice:end`) runs `CloseChannel` (host only), which deletes the channel and records its end; the button defers without a reply and only answers a refusal, because the channel's text chat is deleted with it. On success the popup deletes the prompt and posts the control panel; the panel is not posted before, so its Rename cannot be a second way to name the channel during the countdown.
- **Naming countdown** (the user's request): the host has `NAMING_TIME_LIMIT` (2 minutes, in `temp_channel.py`) to submit the popup, or the channel is deleted. `CreateChannel` adds the channel to `UnnamedChannels`; the client starts one asyncio task per channel (`_start_countdown`, kept in `_countdowns`) that redraws the prompt's countdown (`ui/create_channel.count_down`) and then runs `close_unnamed_channel` at the deadline; `SetNameAndTopic` removes the channel once the host and their input are valid, before it touches Discord. The countdown is visual, at the user's request: `naming_prompt_embed` draws a bar of 10 coloured squares (green, then yellow from 50% left, red below 20%) and the time left. It is redrawn every `COUNTDOWN_STEP` (5) seconds, on whole steps before the deadline, by editing only the embed (the button stays and the host is not pinged again); Discord limits message edits, so do not redraw every second. Redrawing stops when the prompt is deleted (`NotFound`). The task runs even if the prompt cannot be posted, so the channel is still deleted. A restart forgets both the timers and the list, so the channel is kept.
- **Refusals in trigger channels:** joining a voice channel is not an interaction, so the bot cannot reply privately. When `CreateChannel` refuses or fails, the client posts a notice that mentions the member in the trigger channel's text chat, and deletes it when they leave. `NotInTriggerChannel` gets no notice, because the member has already left.
- **One channel per host** (the user's decision): `CreateChannel` raises `AlreadyHostsChannel` while the member hosts an open channel that still has people in it. A hosted channel that is empty or gone is closed instead (`close_if_empty`), so a stale row never blocks anyone. The rule applies across servers.
- **Automatic deletion:** the channel is deleted, and its end recorded, as soon as its last member (bots included) leaves.
- **Host controls:** the bot posts a control panel in each new channel. Only the host may use it to rename the channel, change its user limit (0-99, 0 = none), kick guests (disconnect only), lock or unlock the channel, mute or unmute guests, and end it ("End Room", `tempvoice:endroom`, the same `CloseChannel` and `end_channel` handler as the naming prompt's "End Room", `tempvoice:end`). The host stays the host even after leaving; what should happen then is an open question.
- **Locking** denies Connect to @everyone and to every role with its own overwrite in the channel, and allows it to the host and to the bot's own member. **Unlocking** sets Connect back to the category's value for each of them.
- **Muting** is a server mute. Unmute only lifts mutes the bot applied in that channel, so a host cannot undo a moderator's mute.
- **Open questions:** `docs/Features.md` lists the questions that are not settled yet, such as what happens when the host leaves. Ask the user instead of guessing.

## discord.py details that matter here

- `Guild.create_voice_channel` always sends an empty permission overwrite list, so a new channel does not inherit its category's permissions. `DiscordVoicePlatform` passes the category's overwrites explicitly; keep it that way, or channels in private categories become public.
- The control panel (`HostControlsView`, fixed custom IDs `tempvoice:<action>`) and the naming prompt (`NamingPromptView`, `tempvoice:name`) are persistent views registered once in `setup_hook`, and their buttons act on `interaction.channel_id`. `post_control_panel` and `post_naming_prompt` stop the copy they send, so discord.py does not keep one view in memory per message.
- discord.py 2.7 can set a voice channel's status (`channel.edit(status=...)`) but does not cache it, so the bot cannot read a channel's current topic.
- Discord always labels a modal's submit button "Submit"; a bot cannot change it.
- The client is created with `max_ratelimit_timeout=30` (the smallest discord.py allows). A request that would wait longer, such as a third rename within 10 minutes, raises `discord.RateLimited`, which `DiscordVoicePlatform` turns into `TryAgainLater` (creating a channel included; the client's notice, `creation_refusal`, tells the member when to try again).
- **That setting triggers a discord.py bug** ([#10559](https://github.com/Rapptz/discord.py/issues/10559), open, not fixed in 2.7.1): `Ratelimit.acquire` refuses any request whose bucket resets more than the timeout away, even with requests left. Discord counts channel creation over about a day (limit 2000), so the bot could create only one channel per run, and told members to try again many hours later. `adapters/driving/discord/rate_limits.py` patches `acquire` to refuse early only when the bucket is exhausted; `TempVoiceClient.__init__` applies it. `tests/test_rate_limits.py` fails when a discord.py release fixes the bug; then delete the workaround. Do not remove `max_ratelimit_timeout` instead: a refused rename would then hold that channel's edits (Lock, Set limit) for 10 minutes.
- Discord only lets a bot mute, unmute, move or disconnect members who are in voice, and answers error code 40032 otherwise.
- Discord answers every request about a voice channel the bot cannot Connect to with 403 Missing Access (50001), even edits and deletion, and Manage Channels does not help. Locking once denied Connect to the bot's own roles and left channels that the bot could neither unlock nor delete. So any change to permission overwrites must leave the bot able to connect; `tests/test_locking.py` checks this for Lock.
- On Python 3.14, `discord.utils.escape_markdown` triggers a `DeprecationWarning` from inside discord.py (`re.sub` with a positional `count`). It is harmless.
- Put `TextInput`s in a modal inside `discord.ui.Label`. A `TextInput`'s own `label` is deprecated since discord.py 2.6.
- The client only uses the `guilds` and `voice_states` intents, neither of them privileged. discord.py caches every member who is in a voice channel, so `guild.get_member` returning `None` means the member is not connected to voice.

## Database schema

The schema is in `bot/adapters/driven/sqlite/dbscript.sql`, and `SqliteChannelRepository.open` runs it on every start-up. It has one table, `temp_channels`, with one row per channel the bot created. The row holds the channel's host, its start and end times, the name and topic it was created with (now always its temporary name, such as "🏠Nikhil's Room", and no topic), and the ID of the message with the control buttons. That last column (`control_message_id`) is not filled in yet, because the persistent panel works without it. The script uses `IF NOT EXISTS` throughout, so running it again is harmless. It sticks to SQL that Postgres also accepts, for the planned Postgres adapter.

Rows are kept after the channel is deleted: closing a channel sets `ended_at` with `CURRENT_TIMESTAMP` and does not delete the row. Any query for current channels must filter on `ended_at IS NULL`.

A partial unique index on `host_id WHERE ended_at IS NULL` enforces one open channel per host in the database too. It was made unique before any database existed; changing an index in `dbscript.sql` does not alter an existing database, because of `IF NOT EXISTS`.

The user decided not to record muted guests in the database, so do not add a table for them.

## Configuration and deployment

- Settings come from `.env` (ignored by git): `DISCORD_TOKEN`, `TRIGGER_CHANNEL_IDS` (comma-separated; parsed by `main.parse_channel_ids`), and optionally `BUG_REPORT_CHANNEL_ID` (`main.parse_optional_channel_id`) and `DATABASE_PATH` (default `bot.db`). `.env.example` documents them.
- The bot needs these permissions: View Channels, Send Messages (in the trigger channels, for notices, and in the channels it creates), Embed Links (in the channels it creates); Manage Channels, Manage Roles (to edit channel permissions when locking), Move Members (to move and kick), Mute Members, Connect and Set Voice Channel Status. Discord only lets the bot set permission overwrites for permissions it holds itself, so a category with custom overwrites may need more.
- The deployment target is **Ubuntu 20.04.6 LTS** (see `docs/Documents.md`). Ubuntu 20.04's system Python is 3.8, much older than the 3.14 this project requires, so the deployment instructions should provision Python through uv (`uv python install`) and not through apt.
