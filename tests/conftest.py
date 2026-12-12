import pytest

from tests.fakes import FakeMutedGuests, FakePlatform, FakeRepository


@pytest.fixture
def platform() -> FakePlatform:
    return FakePlatform()


@pytest.fixture
def repository() -> FakeRepository:
    return FakeRepository()


@pytest.fixture
def muted_guests() -> FakeMutedGuests:
    return FakeMutedGuests()
