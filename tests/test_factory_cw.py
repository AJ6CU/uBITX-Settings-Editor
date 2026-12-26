"""
The factory CW sidetone and speed (2026-12-26): shown as "not set" when the
firmware wouldn't accept them (a blank or stale factory copy: 4294967295 Hz),
never written back as such, and settable like the master calibration and SSB
BFO -- <- resets from the factory value, -> copies the current one over it
with factory updates enabled.

    python3 tests/test_factory_cw.py

Runs without Tk: the methods are lifted out with ast.
"""
import os, ast, textwrap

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
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        try: G[node.targets[0].id] = ast.literal_eval(node.value)
        except Exception: pass
NOT_SET = G.get("FACTORY_NOT_SET", "not set")

_INNER = {}
def inner(cls_name, wanted):
    if cls_name not in _INNER:
        src = read("eepromObj.py"); lines = src.split("\n")
        outer = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "eepromObj")
        c = next(n for n in outer.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
        ns = dict(G, bitarray=object, bytes=bytes); fns = {}
        for n in c.body:
            if isinstance(n, ast.FunctionDef) and n.name != "__init__":
                body = lines[n.lineno - 1:n.end_lineno]
                indent = len(body[0]) - len(body[0].lstrip())
                body = [l[indent:] if l[:indent].strip() == "" else l.lstrip() for l in body]
                try:
                    exec("\n".join(body), ns); fns[n.name] = ns[n.name]
                except SyntaxError:
                    pass            # a helper written oddly; the ones tested here parse

        _INNER[cls_name] = type(cls_name, (), fns)()
    obj = _INNER[cls_name]
    for w in wanted: assert hasattr(obj, w), w
    return obj

class Value: text = None

def decode(name, at, data):
    buf = bytearray(2048); buf[at:at + len(data)] = bytes(data); v = Value()
    getattr(inner("getters", [name]), name)(name, buf, at, v, None, None)
    return v.text

class Dirty(list):
    def __init__(self): super().__init__([0] * 2048)

def encode(name, at, text, start=b"\xAA\xAA\xAA\xAA"):
    buf = bytearray(2048); buf[at:at + 4] = start
    getattr(inner("setters", [name]), name)(name, buf, Dirty(), at, text, None, None)
    return bytes(buf[at:at + 4])

@case("factory sidetone: shown when the firmware would take it, \"not set\" otherwise")
def _():
    assert decode("FACTORY_VALUES_CW_SIDETONE", 89, (700).to_bytes(4, "little")) == "700"
    assert decode("FACTORY_VALUES_CW_SIDETONE", 89, b"\xff\xff\xff\xff") == NOT_SET
    assert decode("FACTORY_VALUES_CW_SIDETONE", 89, bytes(4)) == NOT_SET
    assert decode("FACTORY_VALUES_CW_SIDETONE", 89, (2001).to_bytes(4, "little")) == NOT_SET

@case("factory speed: WPM from the dot length; blank flash \"not set\"; zero the default")
def _():
    assert decode("FACTORY_VALUES_CW_SPEED", 93, (60).to_bytes(2, "little")) == "20"
    assert decode("FACTORY_VALUES_CW_SPEED", 93, b"\xff\xff") == NOT_SET
    assert decode("FACTORY_VALUES_CW_SPEED", 93, b"\x00\x00") == G["DEFAULTCWSPEED"]
    assert decode("FACTORY_VALUES_CW_SPEED", 93, (300).to_bytes(2, "little")) == "4"     # over 255: both bytes

@case("\"not set\" is never written back; a real value is")
def _():
    assert encode("FACTORY_VALUES_CW_SIDETONE", 89, NOT_SET) == b"\xAA" * 4
    assert encode("FACTORY_VALUES_CW_SPEED", 93, NOT_SET) == b"\xAA" * 4
    assert encode("FACTORY_VALUES_CW_SIDETONE", 89, "750") == (750).to_bytes(4, "little")
    assert encode("FACTORY_VALUES_CW_SPEED", 93, "20")[:2] == (60).to_bytes(2, "little")

class Var:
    def __init__(self, v=""): self.v = v
    def get(self): return self.v
    def set(self, v): self.v = v

class Button:
    def __init__(self): self.state = "disabled"
    def configure(self, **kw): self.state = kw.get("state", self.state)

def notebook():
    src = read("SettingsNotebook.py")
    cls = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "SettingsNotebook")
    names = ("Reset_CW_Sidetone_To_Factory", "Copy_CW_Sidetone_Over_Factory_Value",
             "Reset_CW_Speed_To_Factory", "Copy_CW_Speed_Over_Factory_Value", "Factory_Settings_Enable_CB")
    ns = dict(G, tkinter=type("tk", (), {"messagebox": type("mb", (), {"askyesno": staticmethod(lambda **k: True)})}))
    fns = {}
    for n in cls.body:
        if isinstance(n, ast.FunctionDef) and n.name in names:
            exec(textwrap.dedent(ast.get_source_segment(src, n)), ns); fns[n.name] = ns[n.name]
    for n in names: assert n in fns, n
    nb = type("NB", (), fns)()
    for v in ("CW_SIDETONE", "CW_SPEED_WPM", "FACTORY_VALUES_CW_SIDETONE", "FACTORY_VALUES_CW_SPEED",
              "FACTORY_SETTING_PROTECTION"):
        setattr(nb, v, Var())
    for b in ("MASTER_CAL", "USB_CAL", "CW_SIDETONE", "CW_SPEED"):
        setattr(nb, b + "_COPY_FACTORY_BUTTON", Button())
    return nb

@case("-> copies the current sidetone and speed over the factory values")
def _():
    nb = notebook(); nb.CW_SIDETONE.set("650"); nb.CW_SPEED_WPM.set("18")
    nb.FACTORY_VALUES_CW_SIDETONE.set(NOT_SET); nb.FACTORY_VALUES_CW_SPEED.set(NOT_SET)
    nb.Copy_CW_Sidetone_Over_Factory_Value(); nb.Copy_CW_Speed_Over_Factory_Value()
    assert (nb.FACTORY_VALUES_CW_SIDETONE.get(), nb.FACTORY_VALUES_CW_SPEED.get()) == ("650", "18")

@case("<- resets from the factory values, but never from \"not set\"")
def _():
    nb = notebook(); nb.CW_SIDETONE.set("650"); nb.CW_SPEED_WPM.set("18")
    nb.FACTORY_VALUES_CW_SIDETONE.set(NOT_SET); nb.FACTORY_VALUES_CW_SPEED.set(NOT_SET)
    nb.Reset_CW_Sidetone_To_Factory(); nb.Reset_CW_Speed_To_Factory()
    assert (nb.CW_SIDETONE.get(), nb.CW_SPEED_WPM.get()) == ("650", "18")
    nb.FACTORY_VALUES_CW_SIDETONE.set("700"); nb.FACTORY_VALUES_CW_SPEED.set("20")
    nb.Reset_CW_Sidetone_To_Factory(); nb.Reset_CW_Speed_To_Factory()
    assert (nb.CW_SIDETONE.get(), nb.CW_SPEED_WPM.get()) == ("700", "20")

@case("the -> buttons follow \"Enable update of Factory settings\", with the other two")
def _():
    nb = notebook()
    nb.FACTORY_SETTING_PROTECTION.set("YES"); nb.Factory_Settings_Enable_CB()
    assert nb.CW_SIDETONE_COPY_FACTORY_BUTTON.state == "normal" == nb.CW_SPEED_COPY_FACTORY_BUTTON.state
    nb.FACTORY_SETTING_PROTECTION.set("NO"); nb.Factory_Settings_Enable_CB()
    assert nb.CW_SIDETONE_COPY_FACTORY_BUTTON.state == "disabled" == nb.CW_SPEED_COPY_FACTORY_BUTTON.state

@case("the rows exist in the code and the .ui; each factory variable is made once, before use")
def _():
    w = read("settingsnotebookwidget.py"); ui = read(os.path.join("pygubu", "settingsNotebook.ui"))
    for key in ("CW_SIDETONE", "CW_SPEED"):
        for suffix in ("_COPY_BUTTON", "_COPY_FACTORY_BUTTON", "_FACTORY_ROW_LABEL", "_FACTORY_ROW_VALUE"):
            assert f"self.{key}{suffix} = ttk." in w, key + suffix
            assert f'id="{key}{suffix}"' in ui, key + suffix
    for var in ("FACTORY_VALUES_CW_SIDETONE", "FACTORY_VALUES_CW_SPEED"):
        made = w.count(f"self.{var} = tk.StringVar()")
        assert made == 1, (var, made)
        assert w.index(f"self.{var} = tk.StringVar()") < w.index(f"textvariable=self.{var}"), var

print("\n".join(out)); print(f"{sum(o.startswith('PASS') for o in out)} of {len(out)} passed")
