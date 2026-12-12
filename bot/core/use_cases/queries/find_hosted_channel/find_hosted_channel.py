"""Feature 1: the channel a member already hosts, if any (a member hosts one at a time)."""

from bot.core.ports.driven.channel_repository import ChannelRepository
from bot.core.ports.driven.voice_platform import VoicePlatform
from bot.core.ports.driving.queries.create_channel import (
    FindHostedChannelRequest,
    FindHostedChannelUseCase,
)


class FindHostedChannel(FindHostedChannelUseCase):
    def __init__(self, *, platform: VoicePlatform, repository: ChannelRepository) -> None:
        self._platform = platform
        self._repository = repository

    async def execute(self, request: FindHostedChannelRequest) -> int | None:
        hosted = await self._repository.get_open_hosted_by(request.member_id)
        if hosted is None:
            return None
        # The same rule as CreateChannel: a channel nobody is in, or that no
        # longer exists, does not count.
        if not await self._platform.count_members(hosted.channel_id):
            return None
        return hosted.channel_id
