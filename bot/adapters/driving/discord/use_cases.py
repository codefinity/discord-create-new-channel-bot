"""The use cases the Discord adapter calls, each typed by its driving port.

main.py builds the implementations and hands them to the client. Commands
change something; queries only read.
"""

from dataclasses import dataclass

from bot.core.ports.driving.commands.create_channel import CreateChannelUseCase
from bot.core.ports.driving.commands.host_controls import (
    KickGuestUseCase,
    LockChannelUseCase,
    MuteGuestUseCase,
    RenameChannelUseCase,
    SetUserLimitUseCase,
    UnlockChannelUseCase,
    UnmuteGuestUseCase,
)
from bot.core.ports.driving.commands.housekeeping import (
    CloseEmptyChannelUseCase,
    EndDeletedChannelUseCase,
    ReconcileUseCase,
    ReleaseMuteUseCase,
)
from bot.core.ports.driving.queries.create_channel import FindHostedChannelUseCase
from bot.core.ports.driving.queries.host_controls import (
    GetHostedChannelUseCase,
    ListGuestsUseCase,
)


@dataclass(frozen=True)
class UseCases:
    # --- Commands ---
    # Feature 1
    create_channel: CreateChannelUseCase
    # Features 3 to 9
    rename_channel: RenameChannelUseCase
    set_user_limit: SetUserLimitUseCase
    kick_guest: KickGuestUseCase
    lock_channel: LockChannelUseCase
    unlock_channel: UnlockChannelUseCase
    mute_guest: MuteGuestUseCase
    unmute_guest: UnmuteGuestUseCase
    # Feature 2 and other housekeeping
    close_empty_channel: CloseEmptyChannelUseCase
    end_deleted_channel: EndDeletedChannelUseCase
    reconcile: ReconcileUseCase
    release_mute: ReleaseMuteUseCase

    # --- Queries ---
    # Feature 1: refuse a member who already hosts a channel before asking for a name
    find_hosted_channel: FindHostedChannelUseCase
    # Features 3 to 9: what the control panel's popups and lists show
    get_hosted_channel: GetHostedChannelUseCase
    list_guests: ListGuestsUseCase
