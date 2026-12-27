# Raw Natural-Language Specification: Web Chat Application

## Overview
Design a full-stack real-time web chat application under the domain `WebChatSystem` supporting user authentication, friend lookup and addition, direct message conversations, group thread creation, and group messaging over a multiplexed TLS WebSocket.

## External Service Bindings
Declare three required external service bindings:
1. `Database` (provider kind `postgres`): stores accounts, friendships, message threads, and messages.
2. `Crypto` (provider kind `argon2id`): hashes client passwords before transmitting login requests.
3. `SessionManager` (provider kind `jwt`): mints and validates session tokens.

## Network Wire Protocol (`WebChatPipe`)
Use a `network` channel with UTF-8 encoding (`NFC` normalization), multiplexed WebSocket path `/chat`, JSON transport encoding, and TLS security. Define eight numbered binary/opcode frames:
- `0x01` `LoginRequest`: `username` (string), `password` (string).
- `0x02` `LoginResponse`: `status` (int32), `token` (string), `reason` (string).
- `0x03` `AddFriendRequest`: `query` (string), `token` (string).
- `0x04` `AddFriendResponse`: `status` (int32), `friend_id` (string), `display_name` (string).
- `0x05` `SendMessageRequest`: `thread_id` (string), `body` (string), `token` (string).
- `0x06` `ChatMessage`: `message_id` (string), `thread_id` (string), `body` (string), `sender_id` (string).
- `0x07` `CreateGroupRequest`: `name` (string), `token` (string).
- `0x08` `CreateGroupResponse`: `status` (int32), `thread_id` (string).

Routing on `Stream`:
- Inbound: `0x01` → `OnLoginPayloadReceived`, `0x03` → `OnAddFriendReceived`, `0x05` → `OnSendMessageReceived`, `0x07` → `OnCreateGroupReceived`.
- Outbound: `LoginResponse` → `0x02`, `AddFriendResponse` → `0x04`, `ChatMessage` → `0x06`, `CreateGroupResponse` → `0x08`.

## Application Logic (`WebChatSystem`)
1. **Login Request (`RequestLogin`, client event):** require non-empty `username` and `password`. Call `Crypto.HashPassword(password)` to produce `hashed_password`, then send `LoginRequest(User: username, Pass: hashed_password)` to server via `ClientEgress`.
2. **Handle Login (`OnLoginPayloadReceived`, server event):** guard on packet type `IO:Frame.LoginRequest`. Query `Database.QueryAccount(payload.username)` as `account_record`. If `account_record.exists == false`, send `LoginResponse(Status: ChatStatus:InvalidCredentials)` to `client_id` and exit. If `account_record.password_hash == payload.password`, call `SessionManager.GenerateToken(payload.username)` as `session_token`, call `Database.UpdateLastSeen(payload.username)`, and send `LoginResponse(Status: ChatStatus:Success, Token: session_token)`. Otherwise send `LoginResponse(Status: ChatStatus:InvalidCredentials)`.
3. **Add Friend Request (`RequestAddFriend`, client event):** require non-empty `friend_query` and `session_token`. Send `AddFriendRequest(Query: friend_query, Token: session_token)`.
4. **Handle Add Friend (`OnAddFriendReceived`, server event):** guard on `IO:Frame.AddFriendRequest`. Call `Database.ResolveUser(payload.query)` as `target_user`. If `target_user.exists == false`, send `AddFriendResponse(Status: ChatStatus:UserNotFound)` and exit. Otherwise call `Database.AddFriendship(payload.token, target_user.id)` and send `AddFriendResponse(Status: ChatStatus:Success, FriendId: target_user.id, DisplayName: target_user.display_name)`.
5. **Send Message Request (`RequestSendMessage`, client event):** require non-empty `thread_id`, `message_body`, and `session_token`. Send `SendMessageRequest(ThreadId: thread_id, Body: message_body, Token: session_token)`.
6. **Handle Send Message (`OnSendMessageReceived`, server event):** guard on `IO:Frame.SendMessageRequest`. Call `Database.ValidateThreadAccess(payload.token, payload.thread_id)` as `access`. If `access.allowed == false`, exit silently. Otherwise call `Database.StoreMessage(payload.thread_id, payload.body, access.sender_id)` as `message_id` and broadcast `ChatMessage(MessageId: message_id, ThreadId: payload.thread_id, Body: payload.body, SenderId: access.sender_id)` to `payload.thread_id`.
7. **Create Group Request (`RequestCreateGroup`, client event):** require non-empty `group_name` and `session_token`. Send `CreateGroupRequest(Name: group_name, Token: session_token)`.
8. **Handle Create Group (`OnCreateGroupReceived`, server event):** guard on `IO:Frame.CreateGroupRequest`. Call `SessionManager.ValidateToken(payload.token)` as `user`, call `Database.CreateGroupThread(payload.name, user.id)` as `thread_id`, and send `CreateGroupResponse(Status: ChatStatus:Success, ThreadId: thread_id)`.

## User Interface Surfaces (6 Surfaces)
1. **`WebChatLogin`** (`comfortable` density, top-to-bottom, document-order tabbing, narrow breakpoint → `compact`):
   - `LoginShell` (vertical centered stretched stack):
     - `Brand` (centered cluster): `logo` brand icon (size 2) and `title` heading "Messenger".
     - `Form` (vertical stretched stack): `username` field ("Username or email"), masked `password` field ("Password"), `submit` primary action triggering `RequestLogin` ("Sign In"), and `messenger` link to `WebChatMessenger` ("Open messenger").
     - `Feedback` (vertical stack): guarded on `auth_status`: `InvalidCredentials` → danger alert "Invalid credentials"; `Success` → success alert "Signed in".
2. **`WebChatMessenger`** (`comfortable`, top-to-bottom, document-order tabbing, narrow breakpoint → `compact`):
   - `MessengerShell` (vertical stretched stack):
     - `Header` (cluster): heading "Messenger", link `add_friend` to `WebChatAddFriend` ("Add friend"), link `new_group` to `WebChatNewGroup` ("New group chat").
     - `BuddyList` (vertical stretched stack): heading "Contacts", body `buddy_list` bound to `.friends` ("Friends and group threads"), link `open_dm` to `WebChatDM` ("Open direct message"), link `open_group` to `WebChatGroupChat` ("Open group chat").
3. **`WebChatAddFriend`** (`comfortable`):
   - `AddFriendShell` (vertical centered stretched stack): header "Add Friend", form with field `friend_query` bound to `WebChatSystem.friend_query`, submit primary button triggering `RequestAddFriend`, link back to `WebChatMessenger`, and feedback alerts guarded on `friend_status`: `UserNotFound` → danger alert; `Success` → success alert "Friend added" plus link `message` to `WebChatDM` ("Send message").
4. **`WebChatNewGroup`** (`comfortable`):
   - `GroupShell` (vertical centered stretched stack): header "New Group Chat", form with field `group_name` bound to `WebChatSystem.group_name` ("Group name"), primary submit triggering `RequestCreateGroup` ("Create"), link back to `WebChatMessenger` ("Back to messenger"), and feedback guarded on `group_status == Success`: success alert "Group created" and link `open_chat` to `WebChatGroupChat` ("Open group chat").
5. **`WebChatDM`** (`comfortable`, top-to-bottom, document-order tabbing, narrow breakpoint → `compact`):
   - `DMShell` (vertical stretched stack): header cluster (`back` link to `WebChatMessenger`, `peer_name` heading bound to `.peer_display_name`, `peer_status` badge bound to `.peer_status`), scrollable `Messages` region (`message_log` bound to `.messages`, "Direct messages"), and `Compose` stack (`compose` field bound to `WebChatSystem.message_body` labeled "Message", `send` primary action triggering `RequestSendMessage` labeled "Send").
6. **`WebChatGroupChat`** (`comfortable`, top-to-bottom, document-order tabbing, narrow breakpoint → `compact`):
   - `GroupChatShell` (vertical stretched stack): header cluster (`back` link to `WebChatMessenger`, `group_name` heading bound to `.group_name`, `member_count` badge bound to `.member_count`), scrollable `Messages` region (`message_log` bound to `.messages`, "Group messages"), and `Compose` stack (`compose` field bound to `WebChatSystem.message_body` labeled "Message", `send` primary action triggering `RequestSendMessage` labeled "Send").

## Presentation Tokens
Densities: `compact` (spacing 4, scale 0.9), `comfortable` (spacing 8, scale 1.0). Emphasis levels: 1=body, 2=heading, 3=display. Roles: `PrimaryAction` (`$accent`, emphasis 2), `DestructiveAction` (`$danger`, emphasis 2), `Field` (border `$surface-border`, padding `$spacing-2`). All surfaces use `$surface-primary` background; max widths are `60%` for `WebChatLogin`, `WebChatMessenger`, `WebChatAddFriend`, and `WebChatNewGroup`, and `70%` for `WebChatDM` and `WebChatGroupChat`.
