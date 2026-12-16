"""
The Bands tab's region presets, and the kHz format of a band edge.

    python3 tests/test_band_presets.py

Found 2026-12-16 (Mark): Region 2 wrote 15 m into the radio ending at 2145 kHz
-- read back as 2.145 -- because its preset was the NUMBER 21.450 ("21.45"),
and writing strips the dot. All three presets also started 12 m at 24.850.
Runs without Tk: the presets are read from the source with ast.
"""
import ast, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "uBITX_Settings_Editor", "SettingsNotebook.py")
source = open(SRC, encoding="utf-8").read()
tree = ast.parse(source)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SettingsNotebook")
methods = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}

out = []
def case(name):
    def wrap(fn):
        try: fn(); out.append(f"PASS  {name}")
        except AssertionError as e: out.append(f"FAIL  {name}: {e}")
        except Exception as e: out.append(f"FAIL  {name}: {type(e).__name__}: {e}")
    return wrap

def preset(name):
    """{field: value} as the preset sets them, value as written in the source."""
    found = {}
    for call in ast.walk(methods[name]):
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and call.func.attr == "set" and isinstance(call.func.value, ast.Attribute)
                and call.args and isinstance(call.args[0], ast.Constant)):
            found[call.func.value.attr] = call.args[0].value
    return found

def stored_khz(text):
    """What writing does with a value (eepromObj.HAM_BAND_RANGE_START/END)."""
    return int(str(text).translate({ord(c): None for c in "-.,+"}))

REGIONS = ("autoInputRegion1", "autoInputRegion2", "autoInputRegion3")

@case("every preset value is a string (a number loses its trailing zero)")
def _():
    for r in REGIONS:
        for field, value in preset(r).items():
            if field.startswith("HAM_BAND_RANGE"):
                assert isinstance(value, str), f"{r}: {field} = {value!r}"

@case("15 m ends at 21450 kHz in the radio, in every region")
def _():
    for r in REGIONS:
        p = preset(r)
        ends = [stored_khz(v) for f, v in p.items() if f.endswith("_END") and v and stored_khz(v) // 1000 == 21]
        ends += [stored_khz(v) for f, v in p.items() if f.endswith("_END") and v and 2100 <= stored_khz(v) < 2200]
        assert ends == [21450], f"{r}: {ends}"

@case("12 m starts at 24890 kHz in every region")
def _():
    for r in REGIONS:
        starts = [stored_khz(v) for f, v in preset(r).items()
                  if f.endswith("_START") and v and 24000 <= stored_khz(v) < 25000]
        assert starts == [24890], f"{r}: {starts}"

@case("each band ends above its start, and the bands rise (the firmware's band step assumes it)")
def _():
    for r in REGIONS:
        p = preset(r)
        count = int(p["HAM_BAND_COUNT"])
        last = 0
        for i in range(1, count + 1):
            lo, hi = stored_khz(p[f"HAM_BAND_RANGE{i}_START"]), stored_khz(p[f"HAM_BAND_RANGE{i}_END"])
            assert lo < hi, f"{r} band {i}: {lo}-{hi}"
            assert lo >= last, f"{r} band {i} starts below band {i - 1}"
            last = hi

@case("a typed band edge must be 21.450 or 21450 -- '21.45' is refused")
def _():
    assert "kHzFormatOK" in methods, "no kHzFormatOK"
    import textwrap
    code = textwrap.dedent(ast.get_source_segment(source, methods["kHzFormatOK"]))
    ns = {"re": re}
    exec(code, ns)
    ok = ns["kHzFormatOK"]
    for good in ("21.450", "21450", "1.810", "29.700", " 7.000 ", "0"):
        assert ok(good), good
    for bad in ("21.45", "21.4500", "2.1450", "21,450", "abc", "21.450.1"):
        assert not ok(bad), bad

@case("the band validators check the format before the number")
def _():
    for name in ("validate_HAM_BAND_START", "validate_HAM_BAND_END"):
        body = ast.get_source_segment(source, methods[name])
        assert body.index("kHzFormatOK") < body.index("validateFREQKHZ"), name
        assert '"BADKHZ"' in body, name

print("\n".join(out)); print(f"{sum(o.startswith('PASS') for o in out)} of {len(out)} passed")
