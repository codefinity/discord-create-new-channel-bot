import asyncio
import copy

import pytest

from bot.core.domain.errors import (
    AlreadyHostsChannel,
    InvalidChannelName,
    InvalidTopic,
    NotInTriggerChannel,
)
from bot.core.domain.temp_channel import TempChannel
from bot.core.ports.driving.commands.create_channel import CreateChannelRequest
from bot.core.ports.driving.queries.create_channel import FindHostedChannelRequest
from bot.core.use_cases.commands.create_channel import CreateChannel
from bot.core.use_cases.queries.find_hosted_channel import FindHostedChannel
from tests.fakes import GUEST_ID, GUILD_ID, HOST_ID, OTHER_TRIGGER_ID, TRIGGER_ID, open_channel

MEMBER_ID = HOST_ID  # the member who creates the channel becomes its host


@pytest.fixture(autouse=True)
def member_in_trigger_channel(platform):
    platform.voice[MEMBER_ID] = TRIGGER_ID


def create(
    platform, repository, name="Chill room", topic="Late-night chat", trigger_channel_id=TRIGGER_ID
) -> int:
    use_case = CreateChannel(
        platform=platform,
        repository=repository,
        trigger_channel_ids=frozenset({TRIGGER_ID, OTHER_TRIGGER_ID}),
    )
    request = CreateChannelRequest(
        guild_id=GUILD_ID,
        member_id=MEMBER_ID,
        trigger_channel_id=trigger_channel_id,
        name=name,
        topic=topic,
    )
    return asyncio.run(use_case.execute(request))


def test_creates_the_channel_saves_the_host_and_moves_them_in(platform, repository):
    channel_id = create(platform, repository)

    assert platform.created[channel_id] == {
        "guild_id": GUILD_ID,
        "name": "Chill room",
        "topic": "Late-night chat",
        "user_limit": 5,
        "in_category_of": TRIGGER_ID,
    }
    assert repository.added == [
        TempChannel(
            channel_id=channel_id,
            guild_id=GUILD_ID,
            host_id=MEMBER_ID,
            name="Chill room",
            topic="Late-night chat",
        )
    ]
    assert platform.voice[MEMBER_ID] == channel_id
    assert platform.deleted == [] and repository.ended == []


def test_trims_the_name_and_topic_and_treats_a_blank_topic_as_none(platform, repository):
    channel_id = create(platform, repository, name="  Chill room  ", topic="   ")

    assert platform.created[channel_id]["name"] == "Chill room"
    assert platform.created[channel_id]["topic"] is None
    assert repository.added[0].topic is None


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_refuses_an_invalid_name_without_creating_anything(platform, repository, name):
    with pytest.raises(InvalidChannelName):
        create(platform, repository, name=name)
    assert platform.created == {} and repository.added == []


def test_accepts_a_name_of_100_characters_and_a_topic_of_500(platform, repository):
    channel_id = create(platform, repository, name="x" * 100, topic="y" * 500)
    assert platform.created[channel_id]["name"] == "x" * 100


def test_refuses_a_topic_over_500_characters_without_creating_anything(platform, repository):
    with pytest.raises(InvalidTopic):
        create(platform, repository, topic="y" * 501)
    assert platform.created == {} and repository.added == []


def test_refuses_a_member_who_is_not_in_the_trigger_channel(platform, repository):
    platform.voice[MEMBER_ID] = 999  # in some other voice channel

    with pytest.raises(NotInTriggerChannel):
        create(platform, repository)
    assert platform.created == {} and repository.added == []


# --- Several trigger channels -------------------------------------------------


def test_creates_the_channel_in_the_category_of_the_trigger_channel_used(platform, repository):
    platform.voice[MEMBER_ID] = OTHER_TRIGGER_ID

    channel_id = create(platform, repository, trigger_channel_id=OTHER_TRIGGER_ID)

    assert platform.created[channel_id]["in_category_of"] == OTHER_TRIGGER_ID
    assert platform.voice[MEMBER_ID] == channel_id


def test_refuses_a_member_who_moved_to_another_trigger_channel(platform, repository):
    # They clicked the button in TRIGGER_ID, but are now in OTHER_TRIGGER_ID,
    # where they get a new button.
    platform.voice[MEMBER_ID] = OTHER_TRIGGER_ID

    with pytest.raises(NotInTriggerChannel):
        create(platform, repository, trigger_channel_id=TRIGGER_ID)
    assert platform.created == {} and repository.added == []


def test_refuses_a_channel_that_is_not_a_trigger_channel(platform, repository):
    # For example a button posted before the channel was taken out of .env.
    platform.voice[MEMBER_ID] = 999

    with pytest.raises(NotInTriggerChannel):
        create(platform, repository, trigger_channel_id=999)
    assert platform.created == {} and repository.added == []


def test_deletes_and_ends_the_channel_if_the_member_leaves_while_it_is_created(platform, repository):
    platform.after_create = lambda: platform.voice.pop(MEMBER_ID)

    with pytest.raises(NotInTriggerChannel):
        create(platform, repository)

    [channel_id] = platform.created
    assert platform.deleted == [channel_id]
    assert repository.ended == [channel_id]


def test_deletes_and_ends_the_channel_if_discord_says_the_member_left(platform, repository):
    async def member_gone(**_):
        return False

    platform.move_member = member_gone

    with pytest.raises(NotInTriggerChannel):
        create(platform, repository)

    [channel_id] = platform.created
    assert platform.deleted == [channel_id]
    assert repository.ended == [channel_id]


def test_deletes_the_channel_if_saving_it_fails(platform, repository):
    repository.add_error = RuntimeError("disk full")

    with pytest.raises(RuntimeError, match="disk full"):
        create(platform, repository)

    [channel_id] = platform.created
    assert platform.deleted == [channel_id]
    assert repository.ended == []  # there is no row to end
    assert platform.voice[MEMBER_ID] == TRIGGER_ID  # not moved


def test_deletes_and_ends_the_channel_if_moving_the_member_fails(platform, repository):
    platform.move_error = PermissionError("missing Move Members")

    with pytest.raises(PermissionError):
        create(platform, repository)

    [channel_id] = platform.created
    assert platform.deleted == [channel_id]
    assert repository.ended == [channel_id]


# --- One channel per host -----------------------------------------------------

OLD_CHANNEL_ID = 700  # a channel the member created earlier


def find_hosted_channel(platform, repository):
    use_case = FindHostedChannel(platform=platform, repository=repository)
    return asyncio.run(use_case.execute(FindHostedChannelRequest(member_id=MEMBER_ID)))


def test_refuses_a_member_who_hosts_a_channel_with_people_in_it(platform, repository):
    # The member left their channel, but a guest is still in it.
    open_channel(platform, repository, channel_id=OLD_CHANNEL_ID, host_id=MEMBER_ID, members=(GUEST_ID,))

    with pytest.raises(AlreadyHostsChannel) as refusal:
        create(platform, repository)

    assert refusal.value.channel_id == OLD_CHANNEL_ID
    assert platform.created == {} and platform.deleted == []
    assert repository.ended == []
    assert find_hosted_channel(platform, repository) == OLD_CHANNEL_ID


def test_creates_a_channel_once_the_previous_one_has_ended(platform, repository):
    open_channel(platform, repository, channel_id=OLD_CHANNEL_ID, host_id=MEMBER_ID, members=())
    repository.ended.append(OLD_CHANNEL_ID)

    assert find_hosted_channel(platform, repository) is None
    channel_id = create(platform, repository)
    assert platform.voice[MEMBER_ID] == channel_id


def test_closes_a_previous_channel_left_empty_and_creates_the_new_one(platform, repository):
    # It emptied while the bot was offline, and reconcile has not closed it.
    open_channel(platform, repository, channel_id=OLD_CHANNEL_ID, host_id=MEMBER_ID, members=())

    assert find_hosted_channel(platform, repository) is None
    channel_id = create(platform, repository)

    assert platform.deleted == [OLD_CHANNEL_ID]
    assert repository.ended == [OLD_CHANNEL_ID]
    assert platform.voice[MEMBER_ID] == channel_id


def test_records_the_end_of_a_previous_channel_deleted_in_discord(platform, repository):
    open_channel(platform, repository, channel_id=OLD_CHANNEL_ID, host_id=MEMBER_ID, members=())
    del platform.channels[OLD_CHANNEL_ID]  # deleted by an admin while the bot was offline

    assert find_hosted_channel(platform, repository) is None
    channel_id = create(platform, repository)

    assert platform.deleted == []  # nothing left to delete
    assert repository.ended == [OLD_CHANNEL_ID]
    assert platform.voice[MEMBER_ID] == channel_id


def test_a_channel_hosted_by_someone_else_does_not_count(platform, repository):
    open_channel(platform, repository, channel_id=OLD_CHANNEL_ID, host_id=GUEST_ID, members=(GUEST_ID,))

    assert find_hosted_channel(platform, repository) is None
    create(platform, repository)
    assert repository.ended == []


def test_find_hosted_channel_changes_nothing(platform, repository):
    open_channel(platform, repository, channel_id=OLD_CHANNEL_ID, host_id=MEMBER_ID, members=())
    state = [platform.__dict__, repository.__dict__]
    before = copy.deepcopy(state)

    find_hosted_channel(platform, repository)

    assert state == before
