# Features of the BOT

## 1. Create new voice channel
When a member joins one of the voice channels whose ids are listed in the .env file (the trigger channels), it should

a. Post a message with a "Create channel" button in that trigger channel's text chat. Only the member who joined can use the button.
b. When the member clicks the button, ask for the Channel name and topic in a popup. (Discord only lets a bot open a popup in reply to a click or a command, not when someone joins a voice channel.)
c. When the member fills that and clicks on create, create a new channel with the name and topic in that trigger channel's category, move the member into it and make them its host. Discord voice channels have no topic, so the topic is set as the channel's status, which Discord shows under the channel's name.
d. Set the initial number of guests allowed to 5.
e. Record when the channel started.
f. A member can host only one channel at a time. If they already host a channel that still has people in it, the bot refuses when they click the button, before the popup opens, and links to that channel. They can create a new one once everyone has left it. If their old channel has nobody in it, or no longer exists (for example, it emptied while the bot was offline), the bot closes it and creates the new one.

## 2. Delete the voice channel
When everyone leaves the voice channel, the channel should automatically get deleted, and the bot should record when it ended.
If an admin deletes the channel by hand, or the channel empties while the bot is offline, the bot records the end when it notices (see Architecture.md).

## Host controls (features 3 to 9)
When the channel is created, the bot posts a control panel in its text chat with these buttons: Rename, Set limit, Lock, Unlock, Kick, Mute and Unmute. Everyone in the channel can see the panel, but only the host can use it; anyone else who clicks gets a private refusal.

## 3. Rename the channel
The host can rename the channel
Rename opens a popup with the current name filled in. Discord allows a channel to be renamed only twice every 10 minutes; past that, the bot tells the host how long to wait.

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

