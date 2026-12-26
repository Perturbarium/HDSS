from hdss.parse.uio.parse import parse_uio


def test_cumulative_overload_ladder():
    src = """
<IO:Test>
@Channel(type: library)
::hit_man_createHit $HitManCreatehit { message: string, result: string }
    < { c: string }
    < { x: integer, y: integer }
"""
    uio = parse_uio(src)
    frame = uio.frames[0]
    variants = frame.field_variants()
    assert len(variants) == 3
    assert [f["name"] for f in variants[0]] == ["message", "result"]
    assert [f["name"] for f in variants[1]] == ["message", "result", "c"]
    assert [f["name"] for f in variants[2]] == ["message", "result", "c", "x", "y"]


def test_overload_inline():
    src = """<IO:T>
::op $Op { a: string } < { b: integer }
"""
    uio = parse_uio(src)
    assert len(uio.frames[0].field_variants()) == 2
