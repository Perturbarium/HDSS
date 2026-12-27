# HDSS Example: Web Chat

**Parent:** [HDSS](../docs/HDSS.md)

Complete manifest package for a web-based MSN-style messenger: sign in, add friends by email or username, direct messages, and group chats. Each markup file obeys **its own** operator lexicon — see linked specs.

**Wire package:** `@Channel(type: network)` with `[ClientEvent:...]` / `[ServerEvent:...]`. Library-only HDSS uses `[Event:...]` instead — [library-package.md](library-package.md).

The **canonical source files** live in [web-chat/](web-chat/) as an [AIO](../docs/AIO.md) conformance fixture. This document is the annotated walkthrough.

| File | Location | Spec |
|------|----------|------|
| `web_chat.ulm` | [web-chat/logic/](web-chat/logic/web_chat.ulm) | [ULM](../docs/ULM.md) |
| `web_chat.uio` | [web-chat/io/](web-chat/io/web_chat.uio) | [UIO](../docs/UIO.md) |
| `web_chat.uim` | [web-chat/interface/](web-chat/interface/web_chat.uim) | [UIM](../docs/UIM.md) |
| `presentation.yaml` | [web-chat/](web-chat/presentation.yaml) | [UIM §7](../docs/UIM.md#7-presentation-tokens-presentationyaml) |
| `environment.schema.yaml` | [web-chat/](web-chat/environment.schema.yaml) | [AIO §5](../docs/AIO.md#5-agnostic-vs-emit-time-overlays) |
| `web_chat.aio` + `web_chat.min.aio` + `web_chat.map` | [web-chat/](web-chat/) | [AIO](../docs/AIO.md), [BYTECODE](../docs/BYTECODE.md) |

**Emit-time overlays** (not in agnostic AIO):

| File | Location |
|------|----------|
| `target.overlay.yaml.example` | [web-chat/](web-chat/target.overlay.yaml.example) |
| `environment.sealed.yaml.example` | [web-chat/](web-chat/environment.sealed.yaml.example) |

---

## Cross-Markup Anchors

| Anchor | ULM | UIO | UIM |
|--------|-----|-----|-----|
| Sign in | `[ClientEvent:RequestLogin]` | `::0x01 $LoginRequest` | `&username`, `&password`, `&submit` |
| Login response | `[Payload:LoginResponse]` | `::0x02 $LoginResponse` | `&error`, `&ok` |
| Add friend | `[ClientEvent:RequestAddFriend]` | `::0x03 $AddFriendRequest` | `&friend_query`, `&submit` |
| Friend response | `[Payload:AddFriendResponse]` | `::0x04 $AddFriendResponse` | `&not_found`, `&added` |
| Send message (DM) | `[ClientEvent:RequestSendMessage]` | `::0x05 $SendMessageRequest` | `WebChatDM`: `&compose`, `&send` |
| Send message (group) | `[ClientEvent:RequestSendMessage]` | `::0x05 $SendMessageRequest` | `WebChatGroupChat`: `&compose`, `&send` |
| Live message | `[Payload:ChatMessage]` | `::0x06 $ChatMessage` | `&message_log` on chat surfaces |
| Create group | `[ClientEvent:RequestCreateGroup]` | `::0x07 $CreateGroupRequest` | `&group_name`, `&submit` |
| Group response | `[Payload:CreateGroupResponse]` | `::0x08 $CreateGroupResponse` | `&created` |
