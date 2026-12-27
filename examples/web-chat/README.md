# Web Chat — AIO Conformance Fixture

Reference **agnostic** AIO bundle for HDSS. MSN-style web messenger: sign in, add friends by email/username, direct messages, and group chats.

**Wire package:** uses `[ClientEvent:...]` / `[ServerEvent:...]` with `@Channel(type: network)`. For library/capability packages without a client/server, see [library-package.md](../library-package.md).

## Layout

```
web-chat/
├── web_chat.aio                    # source wire (`<<<HDSS/RECORD>>>`) + readable markup
├── web_chat.min.aio                # minified wire + dictionary-compressed bodies (`encoding: bytecode`)
├── web_chat.map                    # expansion map for `.min.aio` (`<<M>>`/`<<MS>>`)
├── logic/web_chat.ulm
├── io/web_chat.uio
├── interface/web_chat.uim              # sign-in surface
├── interface/web_chat_messenger.uim      # contacts hub
├── interface/web_chat_dm.uim           # direct message chat
├── interface/web_chat_group_chat.uim     # group chat
├── interface/web_chat_add_friend.uim
├── interface/web_chat_group.uim        # create group
├── presentation.yaml
├── environment.schema.yaml         # slot declarations only — no secrets
├── target.overlay.yaml.example     # emit-time — not in AIO
└── environment.sealed.yaml.example
```

## Tooling

From [tooling/](../../tooling/):

```bash
cd ../../tooling && pip install -e ".[dev]"

hdss lint ../examples/web-chat/
hdss pack ../examples/web-chat/ -o ../examples/web-chat/web_chat
hdss verify ../examples/web-chat/web_chat.aio
hdss verify ../examples/web-chat/web_chat.min.aio --map ../examples/web-chat/web_chat.map
hdss unminify ../examples/web-chat/web_chat.min.aio --map ../examples/web-chat/web_chat.map
hdss preview ../examples/web-chat/ --open
```

`hdss emit` is planned as contract-only (wire schemas, typed handler stubs, optional route/slot manifests; AI agents write implementation bodies) and is not yet implemented:

```bash
hdss emit . --target target.overlay.yaml.example --env environment.sealed.yaml.example
```

## Annotated walkthrough

See [web-chat.md](../web-chat.md).

## Spec

[docs/AIO.md](../../docs/AIO.md)
