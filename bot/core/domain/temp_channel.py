"""The temporary voice channel, and the rules for its settings."""

from dataclasses import dataclass

from bot.core.domain.errors import InvalidChannelName, InvalidTopic, InvalidUserLimit

# Features.md: "Set the initial number of guests allowed to 5."
# Discord's user limit counts everyone in the channel, the host included.
STARTING_USER_LIMIT = 5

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


def clean_name(raw: str) -> str:
    """Return the name without surrounding spaces, or raise InvalidChannelName."""
    name = raw.strip()
    if not 1 <= len(name) <= NAME_MAX_LENGTH:
        raise InvalidChannelName
    return name


def clean_topic(raw: str | None) -> str | None:
    """Return the topic without surrounding spaces (None if blank), or raise InvalidTopic."""
    topic = (raw or "").strip()
    if len(topic) > TOPIC_MAX_LENGTH:
        raise InvalidTopic
    return topic or None


def clean_user_limit(raw: int) -> int:
    """Return the user limit (0 means no limit), or raise InvalidUserLimit."""
    if not 0 <= raw <= USER_LIMIT_MAX:
        raise InvalidUserLimit
    return raw
