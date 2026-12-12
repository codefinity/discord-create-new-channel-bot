"""Replies and error handling shared by the Discord UI."""

import logging
from datetime import timedelta
from typing import TYPE_CHECKING, cast

import discord

from bot.core.domain.errors import (
    AlreadyHostsChannel,
    CannotTargetHost,
    DomainError,
    GuestNotInChannel,
    InvalidChannelName,
    InvalidTopic,
    InvalidUserLimit,
    NotATempChannel,
    NotInTriggerChannel,
    NotMutedByHost,
    NotTheHost,
    TryAgainLater,
)
from bot.core.domain.temp_channel import NAME_MAX_LENGTH, TOPIC_MAX_LENGTH, USER_LIMIT_MAX

if TYPE_CHECKING:
    from bot.adapters.driving.discord.client import TempVoiceClient

log = logging.getLogger(__name__)


def client_of(interaction: discord.Interaction) -> "TempVoiceClient":
    return cast("TempVoiceClient", interaction.client)


def explain(error: DomainError) -> str:
    """Tell the member, in plain words, why the bot refused."""
    match error:
        case InvalidChannelName():
            return f"The channel name must be 1 to {NAME_MAX_LENGTH} characters long."
        case InvalidTopic():
            return f"The topic can be at most {TOPIC_MAX_LENGTH} characters long."
        case InvalidUserLimit():
            return f"Enter a whole number from 0 to {USER_LIMIT_MAX}. 0 means no limit."
        case NotInTriggerChannel():
            return "You left the channel before yours was ready. Join it again to get one."
        case AlreadyHostsChannel(channel_id=channel_id):
            return (
                f"You already host <#{channel_id}>, and you can host only one channel at a time. "
                "Join it, or come back here once everyone has left it."
            )
        case NotATempChannel():
            return "These controls no longer work: this channel has ended, or I didn't create it."
        case NotTheHost():
            return "Only the channel's host can use these controls."
        case CannotTargetHost():
            return "You can't do that to yourself."
        case GuestNotInChannel():
            return "That member isn't in this channel any more."
        case NotMutedByHost():
            return (
                "I can only unmute guests you muted with these controls, "
                "and only since I last restarted. Ask a moderator instead."
            )
        case TryAgainLater(retry_after=seconds):
            return f"Discord limits how often this can change. Try again {_when(seconds)}."
        case _:
            return "I couldn't do that."


def _when(seconds: float) -> str:
    """When a wait of this many seconds ends, as a timestamp Discord shows as "in 9 minutes",
    "in 17 hours" and so on, in each reader's own time, and counts down by itself."""
    return discord.utils.format_dt(discord.utils.utcnow() + timedelta(seconds=seconds), "R")


async def reply(interaction: discord.Interaction, message: str) -> None:
    """Send a reply only the member can see, whether or not the interaction was answered yet."""
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


async def refuse(interaction: discord.Interaction, error: DomainError) -> None:
    await reply(interaction, explain(error))


async def report_failure(interaction: discord.Interaction, error: Exception) -> None:
    """Log an unexpected error and tell the member something went wrong."""
    log.error("Handling an interaction failed", exc_info=error)
    if isinstance(error, discord.Forbidden):
        message = (
            "I'm missing a permission I need for that. "
            "Ask a server admin to check my permissions."
        )
    else:
        message = "Something went wrong. Please try again."
    await reply(interaction, message)


def creation_refusal(error: DomainError) -> str:
    """Tell a member in a trigger channel why the bot created no channel for them."""
    if isinstance(error, TryAgainLater):
        return (
            "Discord isn't letting me create any more channels in this server for now. "
            f"Try again {_when(error.retry_after)}."
        )
    return explain(error)


def creation_failure(error: Exception) -> str:
    """Tell a member in a trigger channel that something unexpected stopped their channel."""
    if isinstance(error, discord.Forbidden):
        return (
            "I couldn't create your channel because I'm missing a permission. "
            "Ask a server admin to check my permissions."
        )
    return "Something went wrong while creating your channel. Leave this channel and join it again."
