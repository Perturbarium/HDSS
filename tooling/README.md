# HDSS Tooling

Python CLI for HDSS manifest packages: verify, lint, pack, minify, and preview.

## Install

```bash
cd megaliths/hdss/tooling
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Commands

```bash
hdss lint ../examples/web-chat/
hdss pack ../examples/web-chat/ -o /tmp/web_chat    # → web_chat.aio + web_chat.min.aio + web_chat.map
hdss verify /tmp/web_chat.aio
hdss verify /tmp/web_chat.min.aio --map /tmp/web_chat.map
hdss unminify /tmp/web_chat.min.aio --map /tmp/web_chat.map
hdss unpack /tmp/web_chat.min.aio --map /tmp/web_chat.map -o /tmp/pkg/
hdss lint ../examples/web-chat/ --strict
hdss preview ../examples/web-chat/ --open
hdss preview ../examples/web-chat/ --out-dir /tmp/hdss-preview/
```

`pack -o` takes a **basename prefix** (not a directory): `-o web_chat` writes `web_chat.aio`, `web_chat.min.aio`, and `web_chat.map`.

`hdss pack` always emits a source `.aio` and a minified `.min.aio` (compact wire + `encoding: minified`); `.map` pairs with `.min.aio`. `hdss unminify` restores source `.aio` from `.min.aio` + `.map`.

`hdss lint --strict` promotes proven ULM logic-circuit findings (ULM010–ULM014) from warnings to errors. ULM015 (opaque query bindings) stays a warning.

## Parser strategy

Each HDSS subset uses an **isolated** parser under `hdss/parse/`:

| Subset | Strategy | Module |
|--------|----------|--------|
| **UIO** | Lark PEG grammar | `parse/uio/grammar.lark` + transformer |
| **UIM** | Hand-rolled block parser | `parse/uim/parse.py` |
| **ULM** | Regex symbol extraction + AST for circuit lint | `parse/ulm/parse.py`, `parse/ulm/ast.py` |

Grammars must not share operator tables. UIM/ULM do not use Lark at runtime; only UIO does.

### ULM event kinds

| Kind | Use |
|------|-----|
| `[Event:Name]` | Library/domain logic; UIM `on:` for integrator actions |
| `[ClientEvent:Name]` | Wire client initiator |
| `[ServerEvent:Name]` | Wire server inbound handler |

Cross-markup merges all `logic/*.ulm` and `io/*.uio` files. See [library-package.md](../examples/library-package.md).

Compiler/emit is out of scope.
