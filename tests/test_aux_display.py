"""
System Info for KD8CEC 2.0 on the Pico (2026-12-26): the S-meter from the SDR,
"Nextion Protocol" for the display (a Nextion or uBITX CEC Desktop), and the
auxiliary status TFT with its pins -- EXT_AUX_DISPLAY at 1150, then CS, D/C,
SCK, MOSI, MISO and touch CS, 5 bytes each (the firmware's ubitx_eemap.h).

    python3 tests/test_aux_display.py

Runs without Tk: the getters are lifted out of eepromObj.py with ast.
"""
import os, ast, textwrap, re, functools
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

# the lists in globalvars.py, without importing it (it needs Tk)
G = {}
for node in ast.parse(read("globalvars.py")).body:
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) \
            and node.targets[0].id.endswith("_SELECT"):
        G[node.targets[0].id] = ast.literal_eval(node.value)
G["TFT_STATUS_DISPLAY"] = G.get("EXT_AUX_DISPLAY_SELECT", [None] * 3)[2]

FIELDS = {"EXT_AUX_DISPLAY": (1150, 1), "EXT_TFT_CS": (1151, 5), "EXT_TFT_DC": (1156, 5),
          "EXT_TFT_SCK": (1161, 5), "EXT_TFT_MOSI": (1166, 5), "EXT_TFT_MISO": (1171, 5),
          "EXT_TFT_TOUCH_CS": (1176, 5)}

@functools.lru_cache(maxsize=None)    # parsing eepromObj.py takes seconds; once per size
def getters(size=2048):
    src = read("eepromObj.py")
    tree = ast.parse(src)
    outer = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "eepromObj")
    g = next(n for n in outer.body if isinstance(n, ast.ClassDef) and n.name == "getters")
    ns = dict(G, getEEPROM_SIZE=lambda: size, MAXEEPROMSIZE=2048)
    fns = {}
    for n in g.body:
        if isinstance(n, ast.FunctionDef) and n.name != "__init__":
            exec(textwrap.dedent(ast.get_source_segment(src, n)), ns)
            fns[n.name] = ns[n.name]
    return type("Getters", (), fns)()

class Value: text = None

def decode(name, data, size=2048):
    buf = bytearray(2048)
    start, length = FIELDS.get(name, (1068, 1))
    buf[start:start + len(data)] = data
    v = Value()
    getters(size).get(name, name, buf, start, v, None, None)
    return v.text

@case("display: 6 is \"Nextion Protocol\", and System Info's Nextion test uses it")
def _():
    assert G["EXT_DISPLAY_TYPE_SELECT"][6] == "Nextion Protocol", G["EXT_DISPLAY_TYPE_SELECT"]
    assert 'self.EXT_DISPLAY_TYPE.get() == EXT_DISPLAY_TYPE_SELECT[6]' in read("SettingsNotebook.py")
    assert '== "Nextion")' not in read("SettingsNotebook.py")

@case("S-meter: 4 is \"SDR\"; a value past the list is Data Not Available, not an error")
def _():
    v = Value(); buf = bytearray(2048); buf[1068] = 4
    getters().get("EXT_SMETER_SELECTION", "EXT_SMETER_SELECTION", buf, 1068, v, None, None)
    assert v.text == "SDR", v.text
    buf[1068] = 9
    getters().get("EXT_SMETER_SELECTION", "EXT_SMETER_SELECTION", buf, 1068, v, None, None)
    assert v.text == "Data Not Available", v.text

@case("aux display: 2 is the status TFT, 1 none, 0 (older firmware) or junk Data Not Available")
def _():
    assert decode("EXT_AUX_DISPLAY", [2]) == "2.8 TFT SPI status (ILI9341)"
    assert decode("EXT_AUX_DISPLAY", [1]) == "None"
    assert decode("EXT_AUX_DISPLAY", [0]) == "Data Not Available"
    assert decode("EXT_AUX_DISPLAY", [0xFF]) == "Data Not Available"
    assert decode("EXT_AUX_DISPLAY", [2], size=1024) == "N/A"

@case("aux display: 3 and 4 are the status LCD, 16x2 and 20x4 (2.0 0011, 2026-12-30)")
def _():
    assert decode("EXT_AUX_DISPLAY", [3]) == "LCD 16x2 status (I2C)"
    assert decode("EXT_AUX_DISPLAY", [4]) == "LCD 20x4 status (I2C)"

@case("processor: 8 is the Nano R4; a value past the list is Unknown (n), not an error (the station, 2026-12-30)")
def _():
    # The Nano R4 build wrote 8 and the editor stopped with an IndexError on reading.
    for name, at in (("EXT_PROCESSOR_TYPE", 1065), ("EXT_UBITX_BOARD_VERSION", 1064),
                     ("EXT_DISPLAY_TYPE", 1066), ("EXT_SERIAL_TYPE", 1069)):
        v = Value(); buf = bytearray(2048); buf[at] = 8 if name == "EXT_PROCESSOR_TYPE" else 0xFE
        getters().get(name, name, buf, at, v, None, None)
        want = "Arduino Nano R4" if name == "EXT_PROCESSOR_TYPE" else "Unknown (254)"
        assert v.text == want, (name, v.text)
    v = Value(); buf = bytearray(2048); buf[1065] = 9
    getters().get("EXT_PROCESSOR_TYPE", "EXT_PROCESSOR_TYPE", buf, 1065, v, None, None)
    assert v.text == "Unknown (9)", v.text

@case("TFT pins: the pin as written, padding dropped; blank when none, or older firmware")
def _():
    assert decode("EXT_TFT_CS", b"17   ") == "17"
    assert decode("EXT_TFT_TOUCH_CS", b"9    ") == "9"
    assert decode("EXT_TFT_DC", b"     ") == ""
    assert decode("EXT_TFT_DC", bytes(5)) == ""
    assert decode("EXT_TFT_MISO", b"16   ", size=1024) == "N/A"

@case("memory map and template: the seven fields, at the firmware's addresses")
def _():
    mm = ET.parse(os.path.join(SRC, "eeprommemorymap.xml")).getroot()
    tp = ET.parse(os.path.join(SRC, "usermodfiletemplate.xml")).getroot()
    for name, (start, size) in FIELDS.items():
        s = mm.find(f'.//SETTING[@NAME="{name}"]')
        assert s is not None, name
        assert int(s.find("EEPROMStart").text) == start and int(s.find("sizeInBytes").text) == size, name
        assert tp.find(f'.//SETTING[@NAME="{name}"]') is not None, name

@case("never written back: each has a setter that does nothing")
def _():
    src = read("eepromObj.py")
    for name in FIELDS:
        assert len(re.findall(rf"def {name}\(", src)) == 2, name

@case("System Info shows them: in the notebook's list, widgets in the code and in the .ui")
def _():
    nb = read("SettingsNotebook.py"); w = read("settingsnotebookwidget.py")
    ui = read(os.path.join("pygubu", "settingsNotebook.ui"))
    for name in FIELDS:
        assert f"'{name}'" in nb, name
        assert f"self.{name} = tk.StringVar()" in w and f"self.{name}_Label = ttk.Label" in w, name
        assert f'id="{name}_WIDGET"' in ui and f'id="{name}_Label"' in ui, name
    ET.fromstring(ui)

@case("TFT pins greyed unless the status TFT is fitted")
def _():
    nb = read("SettingsNotebook.py")
    assert "self.setTFTPinsState('enabled' if self.EXT_AUX_DISPLAY.get() == TFT_STATUS_DISPLAY else 'disabled')" in nb

print("\n".join(out)); print(f"{sum(o.startswith('PASS') for o in out)} of {len(out)} passed")
