# Universal Interface Markup (UIM)

**Parent:** [HDSS](HDSS.md)  
**Extension:** `.uim`  
**Scope:** Spatial topology, semantic roles, affordances, visibility. Not logic (ULM) or IO contracts (UIO).

---

## 1. Abstract

**UIM** — **U**niversal **I**nterface **M**arkup. The HDSS subset for spatial topology, semantic roles, affordances, and visibility. UIM defines **where** things appear and **what role** they play; an AI synthesis engine maps it to React, SwiftUI, Qt, UMG, etc. without inventing layout. Operators below are valid **in UIM only** — they do not inherit UIO or ULM meanings.

---

## 2. Design Invariants

* **Topology only; no pixels.** Regions and proportions, never absolute coordinates.
* **Closed primitive set.** Finite layout primitives and semantic roles; lintable.
* **Semantic roles, not widgets.** `PrimaryAction` resolves per target at compile time.
* **Ordinal tokens, not aesthetics.** `emphasis: 2` and `$accent` refs — not raw CSS/hex in `.uim`.
* **Document order is canonical.** Sibling order = visual order = tab order.
* **Bind to ULM by reference.** UIM declares placement and role; ULM declares behavior.
* **Breakpoint patches are deltas only.** Unmentioned structure inherits from base tree.

---

## 3. Operator Lexicon

| Operator | Name | Meaning |
|----------|------|---------|
| `#` | Comment | Ignored by compiler |
| `<Surface:Name>` | Surface | Root screen or panel ontology |
| `[Region:Name]` | Region | Named spatial subtree |
| `>` | Nest | Parent contains child |
| `\|` | Sibling | Ordered peer within same parent |
| `@` | Layout directive | Density, flow, breakpoint name |
| `&name` | Slot | Named content / affordance anchor |
| `$token` | Token ref | References `presentation.yaml` value |
| `%Type(...)` | Presentation | Non-interactive visual primitive |
| `?` | Visibility guard | Shows slot when ULM state matches |
| `!` | Affordance | Interactive element bound to ULM ref |
| `~` | Breakpoint patch | Opens delta-only override block |

**Not valid in UIM:** UIO frame IDs (`::`), ULM pipes/transitions (`->`, `=>` as logic), UIO `@Transport`.

Proportions are parameters on primitives: `Split(0.3)`, `Stack(V, stretch)`.

---

## 4. Layout Primitives (Closed Set)

| Primitive | Purpose |
|-----------|---------|
| `Stack(axis, align, justify)` | Linear children along `H` or `V` |
| `Grid(cols, rows)` | Explicit grid |
| `Split(ratio)` | Two-pane divider |
| `Overlay(z)` | Layered regions (modal, toast, HUD) |
| `Scroll` | Overflow container |
| `Cluster` | Tight grouping (toolbar, button row) |
| `Rail` | Persistent side region |
| `Canvas` | Free semantic zones (dashboard tiles) |

---

## 5. Semantic Roles (Closed Set)

| Category | Roles |
|----------|-------|
| Chrome | `Header`, `Footer`, `Sidebar`, `StatusBar`, `Toolbar` |
| Content | `Body`, `Section`, `Card`, `List`, `Detail`, `Empty` |
| Input | `Field`, `Toggle`, `Selector`, `Slider` |
| Action | `PrimaryAction`, `SecondaryAction`, `DestructiveAction`, `Link` |
| Feedback | `Alert`, `Badge`, `Progress`, `Toast` |
| Media | `Avatar`, `Icon`, `Thumbnail`, `Chart` |
| Navigation | `NavItem`, `Breadcrumb`, `Tab`, `Step` |

---

## 6. Breakpoint Semantics

Base surface tree is canonical:

```text
effective_layout = base_tree ⊕ breakpoint_patches[narrow]
```

**Allowed overrides:** `@density`, `@flow`, one primitive swap on a named `[Region]`, slot visibility, proportion tweak.

**Forbidden:** Full tree redeclaration, duplicate slot trees, ellipsis placeholders.

When topology is unchanged, declare only what diverges:

```text
@breakpoint(narrow) ~ {
    @density(compact)
}
```

---

## 7. Presentation Tokens (`presentation.yaml`)

Structure lives in `.uim`; skin lives in `presentation.yaml`. UIM references tokens via `$accent`, `$surface-primary`, etc. Target compiler resolves tokens to platform values.

---

## 8. Affordance events (`on:`)

`!PrimaryAction(on: …)` and similar affordances dispatch to ULM by name:

| `on:` target | When |
|--------------|------|
| `[Event:Name]` | **Default** — integrator/library actions (load profile, run job) |
| `[ClientEvent:Name]` | User action on a **wire client** (browser sends login packet) |

Do not use `[ClientEvent:...]` for library integrator shells unless the UI is literally the network client. `[ServerEvent:...]` is not used in UIM (server handlers are reached via UIO ingress, not buttons).

---

## 9. Lint Rules

- Every `!` affordance binds to a valid ULM event or state field.
- Every `?` guard references resolvable ULM state; no embedded logic.
- Every region has exactly one layout primitive.
- Every `&slot` ID is unique within its surface.
- Breakpoint blocks contain only deltas.
- No frame IDs, IO schemas, or service mutations in UIM source.

---

## 10. Example (`game_auth.uim`)

```text
# Universal Interface Markup for Game Authentication
<Surface:GameAuthLogin>

@density(comfortable)
@flow(reading: top-to-bottom, tab: document-order)

[Region:LoginShell] > Stack(V, center, stretch) {
    [Region:Brand] > Cluster(center) {
        &logo    %Icon(brand, size: 2)
        &title   %Text(heading, emphasis: 2) "Game Login"
    }
    |
    [Region:Form] > Stack(V, stretch) {
        &username  !Field(bind: <Domain:GameAuthSystem>.username, label: "Username")
        &password  !Field(bind: <Domain:GameAuthSystem>.password, mask: true, label: "Password")
        &submit    !PrimaryAction(on: [ClientEvent:RequestLogin]) "Sign In"
    }
    |
    [Region:Feedback] > Stack(V) {
        ? .auth_status == <AuthStatus:InvalidCredentials> => &error %Alert(danger) "Invalid credentials"
        ? .auth_status == <AuthStatus:Banned>            => &ban    %Alert(warning) bind: .ban_reason
        ? .auth_status == <AuthStatus:Success>           => &ok     %Alert(success) "Welcome back"
    }
}

@breakpoint(narrow) ~ {
    @density(compact)
}
```

---

## 11. Compressed form (UIM segment)

```text
(SRF:GAL)(RG:LS)>Stk(V,ctr,str){(RG:br)>Clst(ctr){&lg%Icn(br,2),&tl%Txt(hd,2)"Game Login"}|(RG:fm)>Stk(V,str){&un!Fld(bd:DOM:GA.un),&pw!Fld(bd:DOM:GA.pw,m:T),&sb!Pri(on:EV:LPREQ)"Sign In"}|(RG:fb)>Stk(V){?(as)==<AS:IVC>=>&er%Alrt(dng),?(as)==<AS:BN>=>&bn%Alrt(wrn),?(as)==<AS:S>=>&ok%Alrt(suc)}}
```

See [game-auth example](../examples/game-auth.md) for full cross-markup package.
