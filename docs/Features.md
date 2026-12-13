# Features of the BOT

## 1. Create new voice channel
When a member joins one of the voice channels whose ids are listed in the .env file (the trigger channels), it should

a. Create a new voice channel in that trigger channel's category, called "🏠<member>'s Room" for now, with the member's name in the server (for example "🏠Nikhil's Room"). Move the member into it and make them its host.
Every room's name starts with 🏠, so members can tell these rooms from the server's own channels. The bot also puts it in front of the names the host chooses (in e and with Rename), so the host types only the rest, up to 98 characters, and the popups say so. An 🏠 the host types at the start is dropped, so a name never starts with two.
b. Set the initial number of guests allowed to 5.
c. Record when the channel started.
d. If a bug report channel is set in the .env file (BUG_REPORT_CHANNEL_ID) and is in the same server, first post "In case you find any bugs in the bots, please report it in the #channel channel." in a card of its own in the new channel's text chat, where #channel is a link to that channel. Then post a message in the new channel's text chat that asks the host to choose the channel's name and topic, with a "Change name and topic" button. Only the host can use it. (Discord only lets a bot open a popup in reply to a click or a command, not when someone joins a voice channel, so the popup needs this button.) The message shows a countdown of the 2 minutes the host has to do so (see g): a bar of 10 squares and the time left (2:00, 1:55, ...), redrawn every 5 seconds. The bar shrinks as time runs out, and turns from green to yellow (from 1:00) to red (in the last 20 seconds). The message also gives the time at which the channel will be deleted.
e. When the host clicks the button, ask for the channel name and topic in a popup. Both fields start empty, and both are required. When they submit it, rename the channel, set its topic, delete the message, and post the control panel (see Host controls). Discord labels the popup's button "Submit", and a bot cannot change that label. Discord voice channels have no topic, so the topic is set as the channel's status, which Discord shows under the channel's name.
f. A member can host only one channel at a time. If they already host a channel that still has people in it, the bot creates no channel. It tells them so in the trigger channel's text chat, with a link to their channel, and deletes that message when they leave the trigger channel. They can get a new channel once everyone has left the old one. If their old channel has nobody in it, or no longer exists (for example, it emptied while the bot was offline), the bot closes it and creates the new one.
Discord limits how many channels a bot can create in a server in about a day (a few thousand). If the limit is reached, the bot creates no channel, and tells the member in the trigger channel's text chat when they can try again (the same message as in f, deleted when they leave).
g. If the host has not submitted the popup within 2 minutes of the channel's creation, delete the channel, which disconnects everyone in it, and record its end. Submitting it in time keeps the channel, even if Discord then refuses the rename. The bot remembers which channels are waiting for a name only in memory, so if it restarts during those 2 minutes, it keeps the channel.
h. Next to the "Change name and topic" button (see d), the message has a red "End Room" button. When the host clicks it, delete the channel, which disconnects everyone in it, and record its end. Only the host can use it; anyone else who clicks gets a private refusal. The bot sends no reply when it ends the channel, because its text chat goes with it.

## 2. Delete the voice channel
When everyone leaves the voice channel, the channel should automatically get deleted, and the bot should record when it ended.
If an admin deletes the channel by hand, or the channel empties while the bot is offline, the bot records the end when it notices (see Architecture.md).

## Host controls (features 3 to 9)
Once the host has named the channel (feature 1e), the bot posts a control panel in its text chat with these buttons: Rename, Set limit, Lock, Unlock, Kick, Mute, Unmute and End Room. Everyone in the channel can see the panel, but only the host can use it; anyone else who clicks gets a private refusal.
End Room works like the button of the same name in feature 1h: it deletes the channel, which disconnects everyone in it, and records its end, with no reply.

## 3. Rename the channel
The host can rename the channel
Rename opens a popup with the current name filled in, without the 🏠, which the bot adds back. Discord allows a channel to be renamed only twice every 10 minutes; past that, the bot tells the host how long to wait.

## 4. Set Number of users
The host can set the number of guests allowed in the channel
Set limit opens a popup for a number from 0 to 99, where 0 means no limit. The limit counts everyone in the channel, the host included.

## 5. Kick users
The host can kick guests
Kick shows the host a list of the other members in the channel, and disconnects the one they choose. A kicked guest can join again unless the channel is locked.

## 6. Lock channnel
The host can lock channel
After Lock, nobody new can join except the host; members already in the channel stay.

## 7. Unlock channel
The host can unlock channel
After Unlock, anyone who could join before the lock can join again.

## 8. Mute guest
The host can mute guest
Mute shows the guests who are not muted, and server-mutes the one the host chooses. The mute is lifted as soon as the guest is in voice outside this channel. A guest who disconnects is unmuted the next time they join a voice channel; if the bot restarts in between, a moderator has to unmute them. Muted guests are not recorded in the database.

## 9. UnMute guest
The host can UnMute guest
Unmute lists only the guests the host muted with the panel in this channel since the bot last started, so a guest muted by a moderator is not offered and the host cannot undo a moderator's mute.

## Open questions
- If the host leaves while guests stay, nobody can control the channel, and the host cannot create a new channel until that one ends. Should control pass to another member, or should a member be able to claim it?

