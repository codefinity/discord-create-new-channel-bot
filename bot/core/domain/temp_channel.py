"""The temporary voice channel, and the rules for its settings."""

from dataclasses import dataclass
from datetime import timedelta

from bot.core.domain.errors import InvalidChannelName, InvalidTopic, InvalidUserLimit

# Features.md: "Set the initial number of guests allowed to 5."
# Discord's user limit counts everyone in the channel, the host included.
STARTING_USER_LIMIT = 5

# How long the host has, once the channel is created, to choose its name and
# topic. A channel they have not named by then is deleted.
NAMING_TIME_LIMIT = timedelta(minutes=2)

# Discord allows a user limit of 0 (no limit) to 99.
USER_LIMIT_MAX = 99

# Every channel's name starts with this icon (the user's choice), such as
# "🏠Nikhil's Room", so members can tell these rooms from the server's own channels.
ROOM_ICON = "\N{HOUSE BUILDING}"

# Discord allows channel names of 1 to 100 characters. The host chooses the
# part after the icon. The icon is 1 character to Python but 2 in UTF-16,
# which is how JavaScript counts, so 2 are kept for it in case Discord does too.
CHANNEL_NAME_MAX_LENGTH = 100
NAME_MAX_LENGTH = CHANNEL_NAME_MAX_LENGTH - len(ROOM_ICON.encode("utf-16-le")) // 2

# Voice channels have no topic, so the topic is shown as the channel's status,
# which allows 500 characters.
TOPIC_MAX_LENGTH = 500


@dataclass(frozen=True)
class TempChannel:
    """A voice channel the bot created, and the member who hosts it."""

    channel_id: int
    guild_id: int
    host_id: int
    name: str
    topic: str | None


def temporary_name(host_name: str) -> str:
    """The name a new channel has until its host chooses one, such as "🏠Nikhil's Room"."""
    suffix = "'s Room"
    host_name = host_name.strip()[: NAME_MAX_LENGTH - len(suffix)]
    return ROOM_ICON + (f"{host_name}{suffix}" if host_name else "Room")


def room_name(raw: str) -> str:
    """Return the channel's name for the name the host typed, or raise InvalidChannelName.

    The name is trimmed and the icon put in front of it. An icon the host typed
    is dropped, so a name never starts with two.
    """
    name = raw.strip().removeprefix(ROOM_ICON).strip()
    if not 1 <= len(name) <= NAME_MAX_LENGTH:
        raise InvalidChannelName
    return ROOM_ICON + name


def without_icon(channel_name: str) -> str:
    """The part of a channel's name that the host chose, to fill in the Rename popup."""
    return channel_name.removeprefix(ROOM_ICON)


def clean_topic(raw: str) -> str:
    """Return the topic without surrounding spaces, or raise InvalidTopic.

    A topic is required when the host names the channel, so a blank one is refused.
    """
    topic = raw.strip()
    if not 1 <= len(topic) <= TOPIC_MAX_LENGTH:
        raise InvalidTopic
    return topic


def clean_user_limit(raw: int) -> int:
    """Return the user limit (0 means no limit), or raise InvalidUserLimit."""
    if not 0 <= raw <= USER_LIMIT_MAX:
        raise InvalidUserLimit
    return raw
