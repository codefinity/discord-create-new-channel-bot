"""Query port for feature 1: lets the UI refuse a member who already hosts a channel.

It runs before the popup opens, so the member is not asked for a name first.
CreateChannel checks again when it runs.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class FindHostedChannelRequest:
    member_id: int


class FindHostedChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: FindHostedChannelRequest) -> int | None:
        """Return the ID of the channel the member hosts, or None if they host none.

        A channel nobody is in, or that no longer exists, does not count,
        because CreateChannel closes it instead of refusing.
        """
