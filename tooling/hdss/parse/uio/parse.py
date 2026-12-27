from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from lark import Lark, Token, Transformer, v_args
from lark.exceptions import LarkError

from hdss.parse.common import ParseError, SourceSpan

GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")


@dataclass
class UioFrame:
    frame_id: str
    schema_name: str
    fields: list[dict[str, str]] = field(default_factory=list)
    directives: list[dict[str, Any]] = field(default_factory=list)
    overload_extensions: list[list[dict[str, str]]] = field(default_factory=list)

    def field_variants(self) -> list[list[dict[str, str]]]:
        """Cumulative overload ladder: each `< { ... }` appends fields to prior variants."""
        order: list[str] = [f["name"] for f in self.fields]
        types: dict[str, str] = {f["name"]: f["type"] for f in self.fields}
        variants: list[list[dict[str, str]]] = [
            [{"name": n, "type": types[n]} for n in order]
        ]
        for ext in self.overload_extensions:
            for fld in ext:
                if fld["name"] not in types:
                    order.append(fld["name"])
                types[fld["name"]] = fld["type"]
            variants.append([{"name": n, "type": types[n]} for n in order])
        return variants


@dataclass
class UioRoute:
    kind: str
    frame_id: str | None = None
    event: str | None = None
    payload: str | None = None


@dataclass
class UioJunction:
    junction_type: str
    name: str
    routes: list[UioRoute] = field(default_factory=list)


@dataclass
class UioFile:
    io_namespace: str
    span: SourceSpan
    directives: list[dict[str, Any]] = field(default_factory=list)
    frames: list[UioFrame] = field(default_factory=list)
    junctions: list[UioJunction] = field(default_factory=list)
    path: str | None = None


@v_args(inline=True)
class UioTransformer(Transformer):
    def NAME(self, token: Token) -> str:
        return str(token)

    def FRAME_ID(self, token: Token) -> str:
        return str(token)

    def STRING(self, token: Token) -> str:
        return str(token)[1:-1]

    def BARE_VALUE(self, token: Token) -> str:
        return str(token).strip()

    def IDENT(self, token: Token) -> str:
        return str(token)

    def JUNCTION_TYPE(self, token: Token) -> str:
        return str(token)

    def positional_arg(self, value: Any) -> dict[str, Any]:
        return {"name": None, "value": value}

    def named_arg(self, name: str, value: Any) -> dict[str, Any]:
        return {"name": name, "value": value}

    def arg_list(self, *args: dict[str, Any]) -> list[dict[str, Any]]:
        return list(args)

    def schema_fields(self, *fields: dict[str, str]) -> list[dict[str, str]]:
        return list(fields)

    def schema_field(self, name: str, typ: str) -> dict[str, str]:
        return {"name": name, "type": typ}

    def frame_id(self, frame: str) -> str:
        return f"::{frame}"

    def schema_name(self, name: str) -> str:
        return f"${name}"

    def base_body_plain(self, fields: list) -> dict[str, Any]:
        return {"directives": [], "fields": list(fields), "overload_extensions": []}

    def base_body_directive(self, directive: dict, fields: list) -> dict[str, Any]:
        return {"directives": [directive], "fields": list(fields), "overload_extensions": []}

    def overload_add(self, fields: list) -> list:
        return list(fields)

    def schema_body(self, base: dict[str, Any], *extensions: list) -> dict[str, Any]:
        base = dict(base)
        base["overload_extensions"] = [list(ext) for ext in extensions]
        return base

    def frame_schema(
        self,
        frame: str,
        schema: str,
        body: dict[str, Any] | None = None,
    ) -> UioFrame:
        if not body:
            body = {"directives": [], "fields": [], "overload_extensions": []}
        return UioFrame(
            frame_id=frame,
            schema_name=schema,
            fields=body.get("fields", []),
            directives=body.get("directives", []),
            overload_extensions=body.get("overload_extensions", []),
        )

    def directive(self, name: str, args: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {"name": name, "args": args or []}

    def payload_ref(self, name: str) -> str:
        return f"[Payload:{name}]"

    def server_event(self, name: str) -> str:
        return f"[ServerEvent:{name}]"

    def client_event(self, name: str) -> str:
        return f"[ClientEvent:{name}]"

    def logic_event(self, name: str) -> str:
        return f"[Event:{name}]"

    def ingress_route(self, frame: str, event: str) -> UioRoute:
        return UioRoute(kind="ingress", frame_id=frame, event=event)

    def egress_route(self, payload: str, frame: str) -> UioRoute:
        return UioRoute(kind="egress", frame_id=frame, event=payload, payload=payload)

    def route(self, r: UioRoute) -> UioRoute:
        return r

    def route_block(self, *routes: UioRoute) -> list[UioRoute]:
        return list(routes)

    def junction(self, header: tuple[str, str], routes: list[UioRoute]) -> UioJunction:
        jtype, name = header
        return UioJunction(junction_type=jtype, name=name, routes=routes)

    def junction_header(self, jtype: str, name: str) -> tuple[str, str]:
        return jtype, name

    def io_decl(self, name: str) -> str:
        return name

    def start(self, *items: Any) -> UioFile:
        io_namespace = ""
        directives: list[dict[str, Any]] = []
        frames: list[UioFrame] = []
        junctions: list[UioJunction] = []
        for item in items:
            if isinstance(item, str):
                io_namespace = item
            elif isinstance(item, dict) and "name" in item:
                directives.append(item)
            elif isinstance(item, UioFrame):
                frames.append(item)
            elif isinstance(item, UioJunction):
                junctions.append(item)
        if not io_namespace:
            raise ParseError(
                "Missing <IO:...> declaration",
                hint="Start every .uio file with a root namespace declaration, e.g.: <IO:MyPipe>",
            )
        return UioFile(
            io_namespace=io_namespace,
            span=SourceSpan(1, 1),
            directives=directives,
            frames=frames,
            junctions=junctions,
        )


_parser: Lark | None = None


def _get_parser() -> Lark:
    global _parser
    if _parser is None:
        _parser = Lark(
            GRAMMAR_PATH.read_text(encoding="utf-8"),
            parser="lalr",
            maybe_placeholders=False,
        )
    return _parser


def _hint_for_uio_error(exc: LarkError, source: str) -> str:
    expected = getattr(exc, "expected", set()) or set()
    line_num = getattr(exc, "line", None)
    token = getattr(exc, "token", None)
    token_type = getattr(token, "type", "") if token is not None else ""
    line_text = ""
    if isinstance(line_num, int) and 1 <= line_num <= len(source.splitlines()):
        line_text = source.splitlines()[line_num - 1].strip()

    if ("COMMA" in expected or "RBRACE" in expected) and token_type in {"NAME", "IDENT", "TYPE"}:
        return "Separate UIO schema fields with commas, e.g.: { id: string, status: int32 }"
    if "RBRACE" in expected and ":" in line_text:
        return "Separate UIO schema fields with commas, e.g.: { id: string, status: int32 }"
    if "TYPE" in expected:
        return "UIO schema field types must be lowercase identifiers (e.g. string, int32, float, bool)."
    if "Ingress" in line_text or "Egress" in line_text or "->" in line_text:
        return "Ingress routes map '::frame_id -> [Event:Name]'; egress routes map '[Payload:Name] -> ::frame_id'."
    if "::" in line_text or "$" in line_text:
        return "Declare frames as '::frame_id $SchemaName { field: type, ... }' (commas between fields)."
    return "Check UIO syntax: <IO:Name>, @Channel(...), ::frame_id $Schema { a: type, b: type }, and [Ingress/Egress:Name] -> { ... }."


def parse_uio(source: str, path: str | None = None) -> UioFile:
    try:
        tree = _get_parser().parse(source)
    except LarkError as exc:
        line = getattr(exc, "line", None)
        col = getattr(exc, "column", None)
        raise ParseError(
            str(exc),
            path=path,
            line=line if isinstance(line, int) else None,
            col=col if isinstance(col, int) else None,
            hint=_hint_for_uio_error(exc, source),
        ) from exc

    result = UioTransformer().transform(tree)
    if isinstance(result, UioFile):
        result.path = path
        return result
    raise ParseError("Failed to parse UIO", path=path)
