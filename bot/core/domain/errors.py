"""Errors for requests the bot refuses because they break a business rule.

The Discord adapter turns each of these into a message for the member.
"""


class DomainError(Exception):
    """Base class for requests the bot refuses."""


class InvalidChannelName(DomainError):
    """The channel name is blank or too long."""


class InvalidTopic(DomainError):
    """The topic is blank or too long."""


class InvalidUserLimit(DomainError):
    """The user limit is outside the range Discord allows."""


class NotInTriggerChannel(DomainError):
    """The member is not, or no longer, in the trigger channel they asked from."""


class AlreadyHostsChannel(DomainError):
    """The member already hosts a channel, and a member hosts only one at a time."""

    def __init__(self, channel_id: int) -> None:
        super().__init__(channel_id)
        self.channel_id = channel_id


class NotATempChannel(DomainError):
    """The channel is not an open channel created by the bot."""


class NotTheHost(DomainError):
    """Only the channel's host may do this."""


class CannotTargetHost(DomainError):
    """The host tried to kick, mute or unmute themselves."""


class GuestNotInChannel(DomainError):
    """The guest is not, or no longer, in the channel."""


class NotMutedByHost(DomainError):
    """The guest was not muted with the host controls, or the bot has restarted since."""


class TryAgainLater(DomainError):
    """Discord is limiting how often this can be done. Driven adapters raise it."""

    def __init__(self, retry_after: float) -> None:
        super().__init__(retry_after)
        self.retry_after = retry_after
