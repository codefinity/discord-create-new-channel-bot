"""Discord UI for feature 1: the message that asks a new channel's host to name it, and the popup.

The bot creates the channel as soon as a member joins a trigger channel, called
"<member>'s Room". Discord only lets a bot open a popup in reply to a click, so
the bot then posts a message in the new channel with a button that opens it,
and a countdown to when the channel is deleted unless the host names it. Once
they have, the message is replaced by the control panel.
"""

import asyncio
import logging
import math
from datetime import datetime, timedelta
from typing import Any, cast

import discord

from bot.adapters.driving.discord.ui.host_controls import hosted_channel, post_control_panel
from bot.adapters.driving.discord.ui.messages import client_of, refuse, reply, report_failure
from bot.core.domain.errors import DomainError
from bot.core.domain.temp_channel import NAME_MAX_LENGTH, NAMING_TIME_LIMIT, TOPIC_MAX_LENGTH
from bot.core.ports.driving.commands.create_channel import SetNameAndTopicRequest
from bot.core.ports.driving.commands.host_controls import HostActionRequest

log = logging.getLogger(__name__)

# How often the countdown is redrawn. Discord limits how often a bot can edit
# messages, so it cannot be redrawn every second.
COUNTDOWN_STEP = 5  # seconds
COUNTDOWN_BAR_LENGTH = 10  # squares


async def post_bug_report_reminder(channel: discord.VoiceChannel, bug_report_channel_id: int) -> None:
    """Point the members of a new channel to the channel for bug reports, in a card of its own.

    The mention shows as the channel's name, as a link to it.
    """
    embed = discord.Embed(
        description="In case you find any bugs in the bots, please report it in the "
        f"<#{bug_report_channel_id}> channel.",
        colour=discord.Colour.blurple(),
    )
    await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())


async def post_naming_prompt(
    channel: discord.VoiceChannel, host: discord.abc.User, deadline: datetime
) -> discord.Message:
    """Ask the host, in the new channel's text chat, to choose its name and topic before the deadline.

    Return the message, so count_down can redraw its countdown.
    """
    view = NamingPromptView()
    message = await channel.send(
        content=host.mention,
        embed=naming_prompt_embed(deadline, discord.utils.utcnow()),
        view=view,
        allowed_mentions=discord.AllowedMentions(users=[host]),
    )
    # The NamingPromptView registered in setup_hook handles clicks on every
    # prompt, including prompts posted before a restart (see post_control_panel).
    view.stop()
    return message


async def count_down(prompt: discord.Message, deadline: datetime) -> None:
    """Redraw the prompt's countdown every COUNTDOWN_STEP seconds until the deadline.

    Stops early once the prompt is deleted, because the host named the
    channel or the channel was deleted. The redraws fall on whole steps before
    the deadline (1:55, 1:50, ...), so the clock shows round numbers.
    """
    while True:
        left = (deadline - discord.utils.utcnow()).total_seconds()
        next_redraw = (math.ceil(left / COUNTDOWN_STEP) - 1) * COUNTDOWN_STEP  # seconds left then
        if next_redraw <= 0:
            return
        await asyncio.sleep(left - next_redraw)
        try:
            # Only the embed changes: the button stays, and the host is not mentioned again.
            await prompt.edit(embed=naming_prompt_embed(deadline, discord.utils.utcnow()))
        except discord.NotFound:
            return
        except (discord.HTTPException, discord.RateLimited):
            log.warning("Could not redraw the countdown in message %s", prompt.id, exc_info=True)


def naming_prompt_embed(deadline: datetime, now: datetime) -> discord.Embed:
    """The prompt as it looks at a given moment: a bar and a clock showing the time left."""
    left = max(deadline - now, timedelta(0))
    share = left / NAMING_TIME_LIMIT  # 1.0 when the time starts, 0.0 when it runs out
    filled = min(math.ceil(share * COUNTDOWN_BAR_LENGTH), COUNTDOWN_BAR_LENGTH)
    if share > 0.5:
        square, colour = "\N{LARGE GREEN SQUARE}", discord.Colour.green()
    elif share > 0.2:
        square, colour = "\N{LARGE YELLOW SQUARE}", discord.Colour.gold()
    else:
        square, colour = "\N{LARGE RED SQUARE}", discord.Colour.red()
    bar = square * filled + "\N{BLACK LARGE SQUARE}" * (COUNTDOWN_BAR_LENGTH - filled)
    minutes, seconds = divmod(math.ceil(left.total_seconds()), 60)

    embed = discord.Embed(
        title="Name your channel",
        description="Click **Change name and topic** to choose your channel's name and topic. "
        f"If you don't, it will be deleted at {discord.utils.format_dt(deadline, 'T')}.",
        colour=colour,
    )
    embed.add_field(name="Time left", value=f"{bar}  **{minutes}:{seconds:02}**", inline=False)
    return embed


class NamingPromptView(discord.ui.View):
    """The buttons under the prompt. Their fixed custom IDs act on the channel the prompt is in."""

    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Change name and topic",
        style=discord.ButtonStyle.primary,
        custom_id="tempvoice:name",
    )
    async def change(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        # Refuse anyone but the host before the popup opens.
        if await hosted_channel(interaction) is not None:
            await interaction.response.send_modal(NameAndTopicModal())

    @discord.ui.button(
        label="End channel",
        style=discord.ButtonStyle.danger,
        custom_id="tempvoice:end",
    )
    async def end(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        # Acknowledge the click without a visible reply: deleting the channel
        # deletes its text chat, this message included, so the bot only
        # replies if it refuses.
        await interaction.response.defer()
        request = HostActionRequest(
            channel_id=cast(int, interaction.channel_id), actor_id=interaction.user.id
        )
        try:
            await client_of(interaction).use_cases.close_channel.execute(request)
        except DomainError as error:
            await refuse(interaction, error)

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item[Any], /
    ) -> None:
        await report_failure(interaction, error)


class NameAndTopicModal(discord.ui.Modal, title="Name your channel"):
    """The popup that asks for the channel's name and topic. Both start empty, and both are required."""

    def __init__(self) -> None:
        super().__init__()
        self.channel_name: discord.ui.TextInput = discord.ui.TextInput(
            min_length=1,
            max_length=NAME_MAX_LENGTH,
        )
        self.channel_topic: discord.ui.TextInput = discord.ui.TextInput(
            style=discord.TextStyle.paragraph,
            min_length=1,
            max_length=TOPIC_MAX_LENGTH,
        )
        self.add_item(discord.ui.Label(text="Channel name", component=self.channel_name))
        self.add_item(
            discord.ui.Label(
                text="Topic",
                description="Shown under the channel's name in the channel list.",
                component=self.channel_topic,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        # Renaming and setting the topic are two requests to Discord, which can
        # take longer than the 3 seconds Discord allows for a reply.
        await interaction.response.defer(ephemeral=True, thinking=True)
        request = SetNameAndTopicRequest(
            channel_id=cast(int, interaction.channel_id),
            actor_id=interaction.user.id,
            name=self.channel_name.value,
            topic=self.channel_topic.value,
        )
        try:
            name = await client_of(interaction).use_cases.set_name_and_topic.execute(request)
        except DomainError as error:
            await refuse(interaction, error)
            return

        # The prompt has done its job: the control panel takes its place.
        if interaction.message is not None:
            try:
                await interaction.message.delete()
            except discord.NotFound:
                pass  # Already deleted, for example from a second popup.
            except discord.HTTPException:
                log.warning("Could not delete the naming prompt %s", interaction.message.id, exc_info=True)

        message = f"Your channel is now called **{discord.utils.escape_markdown(name)}**."
        channel = interaction.client.get_channel(request.channel_id)
        try:
            if not isinstance(channel, discord.VoiceChannel):
                raise LookupError(f"Voice channel {request.channel_id} not found")
            await post_control_panel(channel, interaction.user)
        except (discord.HTTPException, LookupError):
            log.exception("Could not post the control panel in channel %s", request.channel_id)
            message += " I couldn't post your channel's controls, though."
        await reply(interaction, message)

    async def on_error(self, interaction: discord.Interaction, error: Exception, /) -> None:
        await report_failure(interaction, error)
