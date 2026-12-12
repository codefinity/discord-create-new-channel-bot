import asyncio

from bot.adapters.driven.memory.unnamed_channels import InMemoryUnnamedChannels


def test_remembers_a_channel_until_it_is_removed_once():
    async def scenario():
        unnamed_channels = InMemoryUnnamedChannels()
        await unnamed_channels.add(600)
        return (
            await unnamed_channels.remove(600),
            await unnamed_channels.remove(600),  # already forgotten
            await unnamed_channels.remove(601),  # never added
        )

    assert asyncio.run(scenario()) == (True, False, False)
