"""Lock and Unlock in DiscordVoicePlatform: which overwrites they send to Discord."""

import asyncio
from types import SimpleNamespace

import discord
import pytest

from bot.adapters.driven.discord.voice_platform import DiscordVoicePlatform

CHANNEL_ID = 500
EVERYONE_ID = 1  # @everyone's role has the server's ID.
MEMBERS_ROLE_ID = 2
BOT_ROLE_ID = 3
HOST_ID = 10
GUEST_ID = 11
BOT_ID = 99

Overwrites = dict[object, discord.PermissionOverwrite]


class FakeVoiceChannel(discord.VoiceChannel):
    """A voice channel whose overwrites and category are set by the test."""

    # Shadow discord.py's properties so plain attributes can stand in for them.
    overwrites: Overwrites = {}  # type: ignore[assignment]
    category = None  # type: ignore[assignment]

    def __init__(self, *, guild, overwrites: Overwrites, category) -> None:
        self.guild = guild
        self.overwrites = overwrites
        self.category = category
        self.edits: list[Overwrites] = []

    async def edit(self, *, overwrites: Overwrites, reason: str) -> None:  # type: ignore[override]
        self.edits.append(overwrites)
        self.overwrites = overwrites

    def __repr__(self) -> str:
        return f"<FakeVoiceChannel overwrites={self.overwrites!r}>"


guild = SimpleNamespace(
    me=discord.Object(id=BOT_ID, type=discord.Member),
    get_member=lambda member_id: discord.Object(id=member_id, type=discord.Member),
)


def role(role_id: int) -> discord.Role:
    return discord.Role(guild=guild, state=None, data={"id": role_id, "name": f"role {role_id}"})  # type: ignore[arg-type]


everyone, members_role, bot_role = role(EVERYONE_ID), role(MEMBERS_ROLE_ID), role(BOT_ROLE_ID)
guild.default_role = everyone

PUBLIC: Overwrites = {}
# Only the Members role sees the category; the bot's role was let in so the bot
# can manage its channels.
PRIVATE: Overwrites = {
    everyone: discord.PermissionOverwrite(view_channel=False, connect=False),
    members_role: discord.PermissionOverwrite(view_channel=True, connect=True),
    bot_role: discord.PermissionOverwrite(view_channel=True, connect=True),
}

# Who is who: their own ID and the IDs of their roles besides @everyone.
HOST = (HOST_ID, [MEMBERS_ROLE_ID])
GUEST = (GUEST_ID, [MEMBERS_ROLE_ID])
BOT = (BOT_ID, [BOT_ROLE_ID])


def can_connect(overwrites: Overwrites, who: tuple[int, list[int]]) -> bool:
    """Apply the overwrites in Discord's order to someone whose roles grant Connect.

    @everyone's overwrite first, then the person's other roles' overwrites
    together (an allow beats a deny), then the person's own overwrite.
    """
    member_id, role_ids = who
    by_id = {target.id: overwrite.connect for target, overwrite in overwrites.items()}
    connect = True
    if by_id.get(EVERYONE_ID) is not None:
        connect = by_id[EVERYONE_ID]
    role_values = {by_id.get(role_id) for role_id in role_ids}
    if True in role_values:
        connect = True
    elif False in role_values:
        connect = False
    if by_id.get(member_id) is not None:
        connect = by_id[member_id]
    return connect


def copy(overwrites: Overwrites) -> Overwrites:
    return {target: discord.PermissionOverwrite.from_pair(*o.pair()) for target, o in overwrites.items()}


def as_pairs(overwrites: Overwrites) -> dict[int, tuple]:
    return {target.id: o.pair() for target, o in overwrites.items()}


def new_channel(category_overwrites: Overwrites) -> FakeVoiceChannel:
    """A channel as the bot creates it: with a copy of its category's overwrites."""
    category = SimpleNamespace(overwrites=category_overwrites)
    return FakeVoiceChannel(guild=guild, overwrites=copy(category_overwrites), category=category)


def platform_for(channel: FakeVoiceChannel) -> DiscordVoicePlatform:
    return DiscordVoicePlatform(SimpleNamespace(get_channel=lambda channel_id: channel))  # type: ignore[arg-type]


def lock(channel: FakeVoiceChannel, *, locked: bool) -> Overwrites:
    platform = platform_for(channel)
    asyncio.run(platform.set_locked(channel_id=CHANNEL_ID, host_id=HOST_ID, locked=locked))
    return channel.edits[-1]


@pytest.mark.parametrize("category", [PUBLIC, PRIVATE], ids=["public", "private"])
def test_the_bot_can_still_connect_to_a_locked_channel(category):
    """Discord refuses every request about a voice channel the bot cannot
    connect to, so without this the bot could not unlock or delete it."""
    overwrites = lock(new_channel(category), locked=True)

    assert can_connect(overwrites, BOT)


@pytest.mark.parametrize("category", [PUBLIC, PRIVATE], ids=["public", "private"])
def test_only_the_host_can_join_a_locked_channel(category):
    overwrites = lock(new_channel(category), locked=True)

    assert can_connect(overwrites, HOST)
    assert not can_connect(overwrites, GUEST)
    assert not can_connect(overwrites, (GUEST_ID, []))


def test_locking_keeps_the_other_permissions():
    overwrites = lock(new_channel(PRIVATE), locked=True)

    viewers = {target.id: o.view_channel for target, o in overwrites.items()}
    assert viewers[EVERYONE_ID] is False
    assert viewers[MEMBERS_ROLE_ID] is True
    assert viewers[BOT_ROLE_ID] is True


@pytest.mark.parametrize("category", [PUBLIC, PRIVATE], ids=["public", "private"])
def test_unlocking_puts_back_the_category_overwrites(category):
    channel = new_channel(category)
    lock(channel, locked=True)

    overwrites = lock(channel, locked=False)

    assert as_pairs(overwrites) == as_pairs(category)


def test_unlocking_keeps_an_overwrite_the_category_gives_the_bot():
    bot = discord.Object(id=BOT_ID, type=discord.Member)
    category = {**PRIVATE, bot: discord.PermissionOverwrite(connect=True, speak=True)}
    channel = new_channel(category)
    lock(channel, locked=True)

    overwrites = lock(channel, locked=False)

    assert as_pairs(overwrites) == as_pairs(category)
