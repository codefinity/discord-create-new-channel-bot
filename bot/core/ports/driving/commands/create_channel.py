"""Command port for feature 1: what the core offers driving adapters for creating a channel."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class CreateChannelRequest:
    guild_id: int
    member_id: int
    trigger_channel_id: int
    """The trigger channel the member asked from. The new channel goes into its category."""
    name: str
    topic: str | None


class CreateChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: CreateChannelRequest) -> int:
        """Create the channel, make the member its host, move them in, and return the channel's ID.

        Raises NotInTriggerChannel unless trigger_channel_id is one of the trigger
        channels and the member is in it, and AlreadyHostsChannel if the member
        hosts a channel that still has people in it (a member hosts one channel
        at a time). Also raises InvalidChannelName or InvalidTopic. Whatever
        goes wrong, no empty channel is left behind.
        """
