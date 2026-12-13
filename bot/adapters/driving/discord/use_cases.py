"""The use cases the Discord adapter calls, each typed by its driving port.

main.py builds the implementations and hands them to the client. Commands
change something; queries only read.
"""

from dataclasses import dataclass

from bot.core.ports.driving.commands.create_channel import (
    CloseChannelUseCase,
    CreateChannelUseCase,
    SetNameAndTopicUseCase,
)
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
    CloseUnnamedChannelUseCase,
    EndDeletedChannelUseCase,
    ReconcileUseCase,
    ReleaseMuteUseCase,
)
from bot.core.ports.driving.queries.host_controls import (
    GetHostedChannelUseCase,
    ListGuestsUseCase,
)


@dataclass(frozen=True)
class UseCases:
    # --- Commands ---
    # Feature 1
    create_channel: CreateChannelUseCase
    set_name_and_topic: SetNameAndTopicUseCase
    close_channel: CloseChannelUseCase  # the End channel button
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
    close_unnamed_channel: CloseUnnamedChannelUseCase
    end_deleted_channel: EndDeletedChannelUseCase
    reconcile: ReconcileUseCase
    release_mute: ReleaseMuteUseCase

    # --- Queries ---
    # Features 1 and 3 to 9: what the popups and the control panel's lists show
    get_hosted_channel: GetHostedChannelUseCase
    list_guests: ListGuestsUseCase
