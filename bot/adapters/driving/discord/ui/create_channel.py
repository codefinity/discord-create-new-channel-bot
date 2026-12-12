"""Discord UI for feature 1: the prompt with the Create channel button, and the popup."""

import logging
import re
from typing import Any

import discord

from bot.adapters.driving.discord.ui.host_controls import post_control_panel
from bot.adapters.driving.discord.ui.messages import client_of, refuse, reply, report_failure
from bot.core.domain.errors import AlreadyHostsChannel, DomainError
from bot.core.domain.temp_channel import NAME_MAX_LENGTH, TOPIC_MAX_LENGTH
from bot.core.ports.driving.commands.create_channel import CreateChannelRequest
from bot.core.ports.driving.queries.create_channel import FindHostedChannelRequest

log = logging.getLogger(__name__)


def build_prompt(member: discord.Member) -> tuple[discord.Embed, discord.ui.View]:
    """Build the message posted when a member joins a trigger channel."""
    embed = discord.Embed(
        title="Create your voice channel",
        description="Click **Create channel** to choose its name and topic.\n"
        "Only you can use this button.",
        colour=discord.Colour.blurple(),
    )
    view = discord.ui.View(timeout=None)
    view.add_item(CreateChannelButton(member.id))
    return embed, view


class CreateChannelButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"tempvoice:create:(?P<member_id>\d+)",
):
    """The Create channel button.

    Its custom ID holds the ID of the member it was posted for, so buttons
    posted before the bot restarts keep working.
    """

    def __init__(self, member_id: int) -> None:
        super().__init__(
            discord.ui.Button(
                label="Create channel",
                style=discord.ButtonStyle.primary,
                custom_id=f"tempvoice:create:{member_id}",
            )
        )
        self.member_id = member_id

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[Any],
        match: re.Match[str],
        /,
    ) -> "CreateChannelButton":
        return cls(int(match["member_id"]))

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.member_id:
            await reply(
                interaction,
                "This button is for another member. Everyone who joins this channel gets their own.",
            )
            return

        # A member hosts one channel at a time. Refuse before asking for a name.
        hosted = await client_of(interaction).use_cases.find_hosted_channel.execute(
            FindHostedChannelRequest(member_id=interaction.user.id)
        )
        if hosted is not None:
            await refuse(interaction, AlreadyHostsChannel(hosted))
            return

        default_name = f"{interaction.user.display_name}'s channel"[:NAME_MAX_LENGTH]
        await interaction.response.send_modal(CreateChannelModal(default_name))


class CreateChannelModal(discord.ui.Modal, title="Create your voice channel"):
    """The popup that asks for the new channel's name and topic."""

    def __init__(self, default_name: str) -> None:
        super().__init__()
        self.channel_name: discord.ui.TextInput = discord.ui.TextInput(
            default=default_name,
            min_length=1,
            max_length=NAME_MAX_LENGTH,
        )
        self.channel_topic: discord.ui.TextInput = discord.ui.TextInput(
            style=discord.TextStyle.paragraph,
            required=False,
            max_length=TOPIC_MAX_LENGTH,
        )
        self.add_item(discord.ui.Label(text="Channel name", component=self.channel_name))
        self.add_item(
            discord.ui.Label(
                text="Topic (optional)",
                description="Shown under the channel's name in the channel list.",
                component=self.channel_topic,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.guild_id is None or interaction.channel_id is None:
            return  # The button is only ever posted in a server's trigger channel.

        # Creating the channel takes several requests to Discord, which can
        # take longer than the 3 seconds Discord allows for a reply.
        await interaction.response.defer(ephemeral=True, thinking=True)
        request = CreateChannelRequest(
            guild_id=interaction.guild_id,
            member_id=interaction.user.id,
            # The button was posted in the trigger channel the member joined.
            trigger_channel_id=interaction.channel_id,
            name=self.channel_name.value,
            topic=self.channel_topic.value,
        )
        try:
            channel_id = await client_of(interaction).use_cases.create_channel.execute(request)
        except DomainError as error:
            await refuse(interaction, error)
            return

        message = f"Created <#{channel_id}> and moved you into it."
        channel = interaction.client.get_channel(channel_id)
        try:
            if not isinstance(channel, discord.VoiceChannel):
                raise LookupError(f"Voice channel {channel_id} not found")
            await post_control_panel(channel, interaction.user)
        except (discord.HTTPException, LookupError):
            log.exception("Could not post the control panel in channel %s", channel_id)
            message += " I couldn't post your channel's controls in it, though."
        await reply(interaction, message)

    async def on_error(self, interaction: discord.Interaction, error: Exception, /) -> None:
        await report_failure(interaction, error)
