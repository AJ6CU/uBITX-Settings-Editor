"""
System Info's "Last Used Frequencies" on KD8CEC 2.0's flash build (2026-12-26):
the radio doesn't save its VFOs (uBITX CEC Desktop keeps them), so a note says
the ones shown may be out of date -- only for a Pico with EEPROM "On Processor".

    python3 tests/test_vfo_note.py

Runs without Tk: the methods are lifted out with ast.
"""
import os, ast, textwrap
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "uBITX_Settings_Editor")

out = []
def case(name):
    def wrap(fn):
        try: fn(); out.append(f"PASS  {name}")
        except AssertionError as e: out.append(f"FAIL  {name}: {e}")
        except Exception as e: out.append(f"FAIL  {name}: {type(e).__name__}: {e}")
    return wrap

def read(name): return open(os.path.join(SRC, name)).read()

G = {}
for node in ast.parse(read("globalvars.py")).body:
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) \
            and node.targets[0].id.endswith("_SELECT"):
        G[node.targets[0].id] = ast.literal_eval(node.value)

class Var:
    def __init__(self, v): self.v = v
    def get(self): return self.v

def check(processor, eeprom):
    src = read("SettingsNotebook.py")
    cls = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "SettingsNotebook")
    fn = next((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "vfosNotSavedByRadio"), None)
    assert fn is not None, "no vfosNotSavedByRadio"
    ns = dict(G); exec(textwrap.dedent(ast.get_source_segment(src, fn)), ns)
    nb = type("NB", (), {})(); nb.EXT_PROCESSOR_TYPE = Var(processor); nb.EXT_EEPROM_TYPE = Var(eeprom)
    return ns["vfosNotSavedByRadio"](nb)

@case("the note: a Pico with its settings On Processor (the flash build)")
def _():
    assert check("Raspberry Pi Pico", "On Processor") is True

@case("no note: a Pico with U4, a Nano, a Teensy, or older firmware")
def _():
    assert check("Raspberry Pi Pico", "External I2C") is False
    assert check("Arduino Nano V3", "On Processor") is False
    assert check("Teensy 4.0", "External I2C") is False
    assert check("Data Not Available", "Data Not Available") is False

@case("shown or hidden on every read, hidden until then; in the code and the .ui")
def _():
    nb = read("SettingsNotebook.py"); w = read("settingsnotebookwidget.py")
    ui = read(os.path.join("pygubu", "settingsNotebook.ui"))
    assert "if self.vfosNotSavedByRadio():\n            self.VFO_STALE_NOTE_LABEL.grid()" in nb
    assert "self.VFO_STALE_NOTE_LABEL.grid_remove()" in nb
    assert "self.VFO_STALE_NOTE_LABEL = ttk.Label(self.System_Info_VFO_Frame)" in w
    assert 'id="VFO_STALE_NOTE_LABEL"' in ui
    ET.fromstring(ui)

@case("below the band list (rows 8-17), not on top of it")
def _():
    import re
    w = read("settingsnotebookwidget.py")
    m = re.search(r"self\.VFO_STALE_NOTE_LABEL\.grid\(\s*column=0, columnspan=5, pady=\"[^\"]*\", row=(\d+)", w)
    assert m and int(m.group(1)) > 17, m and m.group(1)
    rows = [int(r) for r in re.findall(r"HAM_BAND_FREQS\d+_WIDGET\.grid\(\s*column=\d+[^)]*row=(\d+)", w)]
    assert rows and max(rows) < int(m.group(1)), rows

print("\n".join(out)); print(f"{sum(o.startswith('PASS') for o in out)} of {len(out)} passed")
