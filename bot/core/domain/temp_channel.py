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

# Discord allows channel names of 1 to 100 characters. Voice channels have no
# topic, so the topic is shown as the channel's status, which allows 500.
NAME_MAX_LENGTH = 100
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
    """The name a new channel has until its host chooses one, such as "Nikhil's Room"."""
    suffix = "'s Room"
    host_name = host_name.strip()[: NAME_MAX_LENGTH - len(suffix)]
    return f"{host_name}{suffix}" if host_name else "Room"


def clean_name(raw: str) -> str:
    """Return the name without surrounding spaces, or raise InvalidChannelName."""
    name = raw.strip()
    if not 1 <= len(name) <= NAME_MAX_LENGTH:
        raise InvalidChannelName
    return name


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
