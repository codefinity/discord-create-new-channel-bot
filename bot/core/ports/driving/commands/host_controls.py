"""Command ports for features 3 to 9: what the host can do with their channel.

Every command here checks that the member who acted (the actor) hosts the
channel, and raises NotATempChannel or NotTheHost if not.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class HostActionRequest:
    channel_id: int
    actor_id: int


@dataclass(frozen=True)
class RenameChannelRequest(HostActionRequest):
    name: str


@dataclass(frozen=True)
class SetUserLimitRequest(HostActionRequest):
    user_limit: int


@dataclass(frozen=True)
class GuestActionRequest(HostActionRequest):
    guest_id: int


class RenameChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: RenameChannelRequest) -> str:
        """Rename the channel and return the new name.

        Raises InvalidChannelName, or TryAgainLater because Discord only allows
        a channel to be renamed twice every 10 minutes.
        """


class SetUserLimitUseCase(ABC):
    @abstractmethod
    async def execute(self, request: SetUserLimitRequest) -> None:
        """Set how many members can be in the channel (0 means no limit).

        Raises InvalidUserLimit.
        """


class LockChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: HostActionRequest) -> None:
        """Stop anyone except the host from joining. Members already in the channel stay."""


class UnlockChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: HostActionRequest) -> None:
        """Let members join the channel again."""


class KickGuestUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Disconnect a guest from the channel.

        Raises CannotTargetHost or GuestNotInChannel.
        """


class MuteGuestUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Server-mute a guest until they leave the channel or the host unmutes them.

        Raises CannotTargetHost or GuestNotInChannel.
        """


class UnmuteGuestUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Lift a mute the host applied in this channel.

        Raises CannotTargetHost, GuestNotInChannel or NotMutedByHost.
        """
