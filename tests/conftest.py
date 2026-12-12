import pytest

from tests.fakes import FakeMutedGuests, FakePlatform, FakeRepository, FakeUnnamedChannels


@pytest.fixture
def platform() -> FakePlatform:
    return FakePlatform()


@pytest.fixture
def repository() -> FakeRepository:
    return FakeRepository()


@pytest.fixture
def muted_guests() -> FakeMutedGuests:
    return FakeMutedGuests()


@pytest.fixture
def unnamed_channels() -> FakeUnnamedChannels:
    return FakeUnnamedChannels()
