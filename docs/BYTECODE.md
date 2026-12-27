# BYTECODE — Compressed Form & Text Container

**Parent:** [HDSS](HDSS.md), [AIO](AIO.md)  
**Version:** 1.0.0  
**Status:** Normative

---

## 1. Wire delimiters

Two delimiter profiles. **Minified wire is mandatory** whenever any markup record has `encoding: minified` — verbose source delimiters defeat the size goal.

### Source wire (pack, authoring, post-unminify)

| Constant | Line |
|----------|------|
| Record start | `<<<HDSS/RECORD>>>` |
| Body start | `<<<HDSS/BODY>>>` |
| Record end | `<<<HDSS/END>>>` |
| Map start | `<<<HDSS/MAP>>>` |
| Map end | `<<<HDSS/MAP/END>>>` |
| Map record | `<<<HDSS/MAP/RECORD>>>` |
| Map source | `<<<HDSS/MAP/SOURCE>>>` |
| Map symbol | `<<<HDSS/MAP/SYMBOL>>>` |

### Minified wire (post-`hdss minify`)

| Constant | Line |
|----------|------|
| Record start | `<<R>>` |
| Body start | `<<B>>` |
| Record end | `<<E>>` |
| Map start | `<<M>>` |
| Map end | `<<M/E>>` |
| Map record | `<<MR>>` |
| Map source | `<<MS>>` |
| Map symbol | `<<MY>>` |

`hdss minify` rewrites the entire `.aio` and expanded `.map` to minified wire. `hdss unminify` restores source bodies **and** source wire (stub `.map` only).

Bodies must not contain any delimiter line from either profile exactly (diagnostic `MIN007`).

---

## 2. Verify matrix

| State | Map required | Checks |
|-------|--------------|--------|
| Post-pack (all `source`) | optional | record digests, `@manifest`, anchors |
| Post-pack + `--map` | yes | above + `aio_digest` (`AIO010`) |
| Post-minify | **required** | above + `MAP/SOURCE` per minified record |
| Unpack minified | **required** | expand via map (`AIO011`) |

---

## 3. Dictionary compression (`encoding: bytecode`)

Pipeline order is strict: **markup minify** (ULM/UIO/UIM abbreviations) → **manifest/yaml compact** (symbol substitution on `@manifest`, whitespace collapse on YAML) → **obfuscate** (every remaining identifier, path, anchor, domain, method name, and manifest field value → opaque private-use tokens; map stores `token → original`) → **compact manifest wire** (single-letter keys: `A:`, `M:`, `G:`, …) → **dictionary compress** (two-line `.min.aio`, no camelCase splitting). Dictionary compression never runs on source bodies. The `.min.aio` dictionary should contain only opaque tokens, punctuation, `sha256`, and digest hex — never domain/method/UI vocabulary.

After that pipeline, `.min.aio` is **exactly two lines** — dictionary JSON, then payload JSON. No wire delimiters, no plaintext headers.

```
["\n","\t","chat","Service",...]
[[2,3,4,...],[5,6,7,...],...]
```

1. **Line 1 — dictionary** — one JSON array for the whole file. Index `0` is always newline (`\n`); index `1` is always tab (`\t`). Remaining entries are unique words in order of first appearance across **all** records (camelCase-split). If `chat` appears in three files, it has one dictionary entry.
2. **Line 2 — payloads** — JSON array of index arrays, one per record in order: `@manifest` first, then `member:` paths from the manifest. Record metadata (`path`, `subset`, `digest`, …) is recovered from the decoded manifest and path conventions; only bodies are stored on disk.

Tokenization before dictionary build:

- Split camelCase identifiers (`RequestLogin` → `Request`, `Login`).
- Treat two-character operators (`==`, `!=`, `::`, `->`, `=>`, …) as single tokens.
- Other punctuation as single-character tokens.
- Skip spaces and carriage returns (minified markup is space-free; manifest newlines use index `0`).

Round-trip: `text → tokenize → dictionary + indexes → join(dictionary[i])`.

Bodies with `encoding: bytecode` require the paired `.map` for unpack/unminify (same as minified).

---

## 4. Minified body rules

Shared: strip `#` comments (preserved in `MAP/SOURCE`), collapse insignificant whitespace to single line.

### ULM

| Source | Compressed |
|--------|------------|
| `<Domain:X>` | `(DOM:abbr)` |
| `[Event:E]` | `(LEV:abbr)` |
| `[ClientEvent:E]` | `(CEV:abbr)` |
| `[ServerEvent:E]` | `(SEV:abbr)` |
| `!<Service:S>.Method` | `!(SRV:abbr).Methabbr` |
| Event blocks | joined by `\|` |

### UIO

| Source | Compressed |
|--------|------------|
| `<IO:X>` | `(IO:abbr)` |
| `@Channel(type: network)` | `@Chn(net)` |
| `$Schema { f: type }` | `$ABBR{f:typ}` |

### UIM

| Source | Compressed |
|--------|------------|
| `<Surface:X>` | `(SRF:abbr)` |
| `[Region:X]` | `(RG:abbr)` |
| `Stack(V, center, stretch)` | `Stk(V,ctr,str)` |
| `!Field(...)` | `!Fld(...)` |
| `!PrimaryAction(...)` | `!Pri(...)` |

Abbreviation: uppercase initials + consonants, 2–4 chars; suffix on collision (`GA`, `GA2`).

---

## 5. Minify digest rewrite

After minify, `@manifest` member digest lines and `root_digest` must be recomputed from current record bodies.

---

## 6. Tooling layout

```
tooling/hdss/
├── bundle/
│   ├── record.py
│   ├── manifest_text.py
│   └── aio_container.py
├── minify/
│   ├── map_text.py
│   ├── abbrev.py
│   ├── codec.py          # dispatches to subset emitters
│   ├── minify.py
│   ├── restore.py
│   ├── ulm/emit.py
│   ├── uio/emit.py
│   └── uim/emit.py
└── cli.py
```

Digest helpers live in `aio/digest.py` (not JSON index).

---

## Related

- [AIO.md](AIO.md) — `.aio` + `.map` wire format
- [ULM.md](ULM.md) §6, [UIO.md](UIO.md) §7, [UIM.md](UIM.md) §10 — examples
