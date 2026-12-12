"""The Discord client: receives events from Discord and hands them to the core (driving adapter)."""

import logging
from collections.abc import Awaitable

import discord

from bot.adapters.driving.discord.ui.create_channel import CreateChannelButton, build_prompt
from bot.adapters.driving.discord.ui.host_controls import HostControlsView
from bot.adapters.driving.discord.use_cases import UseCases
from bot.core.ports.driving.commands.housekeeping import ReleaseMuteRequest

log = logging.getLogger(__name__)

# The shortest wait discord.py allows before it raises RateLimited instead of
# waiting, for example 10 minutes for a third rename. See voice_platform.py.
MAX_RATE_LIMIT_WAIT = 30.0


class TempVoiceClient(discord.Client):
    def __init__(self, *, trigger_channel_ids: frozenset[int]) -> None:
        intents = discord.Intents.none()
        intents.guilds = True  # channels and categories
        intents.voice_states = True  # who joins and leaves voice channels
        super().__init__(intents=intents, max_ratelimit_timeout=MAX_RATE_LIMIT_WAIT)
        self.trigger_channel_ids = trigger_channel_ids
        self._use_cases: UseCases | None = None
        # The prompt posted for each member in a trigger channel, so it can be
        # removed when they leave (including when they are moved into their new
        # channel). A member is in one voice channel at a time, so they have at
        # most one prompt. Prompts posted before a restart are not tracked.
        self._prompts: dict[int, tuple[discord.Message, discord.ui.View]] = {}

    # The use cases need a VoicePlatform, which needs this client, so main.py
    # sets them after creating the client instead of passing them in.
    @property
    def use_cases(self) -> UseCases:
        if self._use_cases is None:
            raise RuntimeError("main.py must set use_cases before the bot starts")
        return self._use_cases

    @use_cases.setter
    def use_cases(self, use_cases: UseCases) -> None:
        self._use_cases = use_cases

    async def setup_hook(self) -> None:
        # Lets Create channel buttons posted before a restart keep working.
        self.add_dynamic_items(CreateChannelButton)
        # Handles clicks on every control panel, including panels posted before a restart.
        self.add_view(HostControlsView())

    async def on_ready(self) -> None:
        for channel_id in sorted(self.trigger_channel_ids):
            channel = self.get_channel(channel_id)
            if isinstance(channel, discord.VoiceChannel):
                log.info("Watching trigger channel %r in %r", channel.name, channel.guild.name)
            else:
                log.error(
                    "Trigger channel %s in TRIGGER_CHANNEL_IDS is not a voice channel the bot can see",
                    channel_id,
                )
        # Channels may have emptied or been deleted while the bot was offline.
        await _log_failure("reconcile channels", self.use_cases.reconcile.execute())

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        before_id = before.channel.id if before.channel is not None else None
        after_id = after.channel.id if after.channel is not None else None
        if before_id == after_id:
            return  # Muted, deafened, started a stream...: they did not move.

        if not member.bot:
            if after_id in self.trigger_channel_ids and isinstance(after.channel, discord.VoiceChannel):
                # Also removes their prompt in another trigger channel they came from.
                await self._post_prompt(member, after.channel)
            elif before_id in self.trigger_channel_ids:
                await self._remove_prompt(member.id)

        await _log_failure(
            "release a mute",
            self.use_cases.release_mute.execute(
                ReleaseMuteRequest(guild_id=member.guild.id, member_id=member.id, channel_id=after_id)
            ),
        )
        if before_id is not None:
            await _log_failure(
                "close an empty channel", self.use_cases.close_empty_channel.execute(before_id)
            )

    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        await _log_failure(
            "record a deleted channel", self.use_cases.end_deleted_channel.execute(channel.id)
        )

    async def _post_prompt(self, member: discord.Member, channel: discord.VoiceChannel) -> None:
        embed, view = build_prompt(member)
        try:
            message = await channel.send(
                content=member.mention,
                embed=embed,
                view=view,
                allowed_mentions=discord.AllowedMentions(users=[member]),
            )
        except discord.HTTPException:
            log.exception("Could not post the Create channel button in %r", channel.name)
            return

        await self._remove_prompt(member.id)  # In case an older one is still there.
        self._prompts[member.id] = (message, view)
        if member.id not in channel.voice_states:
            # They left while the prompt was being posted.
            await self._remove_prompt(member.id)

    async def _remove_prompt(self, member_id: int) -> None:
        prompt = self._prompts.pop(member_id, None)
        if prompt is None:
            return
        message, view = prompt
        view.stop()
        try:
            await message.delete()
        except discord.NotFound:
            pass  # Already deleted.
        except discord.HTTPException:
            log.warning("Could not delete the Create channel prompt %s", message.id, exc_info=True)


async def _log_failure(what: str, work: Awaitable[None]) -> None:
    """Run one piece of housekeeping, logging a failure so the next piece still runs."""
    try:
        await work
    except Exception:
        log.exception("Could not %s", what)
