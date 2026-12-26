# Library HDSS package (no wire client/server)

Pattern for **capability libraries** — API catalogs in UIO, behavior in ULM with `[Event:...]`, optional integrator UIM. No `[ServerEvent:...]` / `[ClientEvent:...]` unless the library itself implements a network protocol.

## Layout

```
library-pkg/
├── io/modules.uio              # @Channel(type: compile_time) semantic registry
├── io/domain_*.uio             # normative :: slugs + reference catalog
├── logic/runtime.ulm           # [Event:CompositeResolve] load + service bind
├── logic/domain_*.ulm          # [Event:...] behavior
├── interface/*_composite.uim   # !PrimaryAction(on: [Event:...])
├── presentation.yaml
└── environment.schema.yaml     # <Service:...> slots for external deps
```

## What is *not* in a library package

- No `[Ingress:...]` table mapping every `::slug` to a fake "server" handler (unless you truly have ingress).
- No per-method `[ServerEvent:OnMethodFoo]` stubs.
- No `ClientEvent` on integrator buttons — use `[Event:CompositeResolve]` (or similar).

## Lint

```bash
hdss lint path/to/library-pkg
```

## Contrast: wire fixture

[web-chat](web-chat.md) uses `@Channel(type: network)`, `[Ingress: Stream]`, and `[ClientEvent:...]` / `[ServerEvent:...]` because it models a browser and server.
