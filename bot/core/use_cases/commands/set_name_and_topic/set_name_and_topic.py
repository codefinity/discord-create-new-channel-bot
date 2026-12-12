"""Feature 1, once the channel exists: its host chooses its name and topic."""

from bot.core.domain.errors import NotATempChannel
from bot.core.domain.temp_channel import clean_name, clean_topic
from bot.core.ports.driven.channel_repository import ChannelRepository
from bot.core.ports.driven.unnamed_channels import UnnamedChannels
from bot.core.ports.driven.voice_platform import VoicePlatform
from bot.core.ports.driving.commands.create_channel import (
    SetNameAndTopicRequest,
    SetNameAndTopicUseCase,
)
from bot.core.use_cases.host_access import require_host


class SetNameAndTopic(SetNameAndTopicUseCase):
    def __init__(
        self,
        *,
        platform: VoicePlatform,
        repository: ChannelRepository,
        unnamed_channels: UnnamedChannels,
    ) -> None:
        self._platform = platform
        self._repository = repository
        self._unnamed_channels = unnamed_channels

    async def execute(self, request: SetNameAndTopicRequest) -> str:
        channel = await require_host(self._repository, request.channel_id, request.actor_id)
        name = clean_name(request.name)
        topic = clean_topic(request.topic)
        state = await self._platform.get_channel_state(channel.channel_id)
        if state is None:
            raise NotATempChannel  # Deleted in Discord, and its end not recorded yet.

        # The host has answered in time, so the channel stays, even if Discord
        # refuses the changes below. Stopping the countdown before them means
        # it cannot run out while they are being made.
        await self._unnamed_channels.remove(channel.channel_id)

        # Only Discord is updated: the database keeps the name the channel was
        # created with (see Data Ownership in Architecture.md).
        # Discord allows two renames every 10 minutes, so keeping the name does
        # not spend one. Renaming first means that if Discord refuses, the topic
        # has not changed either.
        if name != state.name:
            await self._platform.rename_channel(channel.channel_id, name)
        # A new channel has no topic, so a blank one needs no change.
        if topic is not None:
            await self._platform.set_topic(channel.channel_id, topic)
        return name
