"""
The CW delays the editor accepts are the ones the radio keeps.

    python3 tests/test_cw_bounds.py

Found 2026-12-24 (Mark): a delay to RX of 0 was written, and the radio read
back 600 ms -- KD8CEC replaces anything under 10 or over 2500 ms as it
boots. Both delays are one byte in EEPROM. Runs without Tk.
"""
import ast, os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "uBITX_Settings_Editor", "SettingsNotebook.py")
tree = ast.parse(open(SRC, encoding="utf-8").read())
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SettingsNotebook")
consts = {n.targets[0].id: ast.literal_eval(n.value) for n in cls.body
          if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
          and n.targets[0].id.endswith("_BOUNDS")}

out = []
def case(name):
    def wrap(fn):
        try: fn(); out.append(f"PASS  {name}")
        except AssertionError as e: out.append(f"FAIL  {name}: {e}")
    return wrap

@case("delay back to RX: 10-2500 ms, what KD8CEC keeps (10 ms units, 1-250)")
def _():
    b = consts["CW_DELAY_MS_BOUNDS"]
    assert (b["LOW"], b["HIGH"]) == (10, 2500), b

@case("delay before TX: fits its byte in 2 ms units (at most 510)")
def _():
    b = consts["CW_START_MS_BOUNDS"]
    assert b["LOW"] >= 0 and b["HIGH"] // 2 <= 255, b

for line in out:
    print(line)
raise SystemExit(any(l.startswith("FAIL") for l in out))
