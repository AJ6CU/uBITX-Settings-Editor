"""
After writing to the radio, wait for it to save (KD8CEC 2.0 on the Pico saves
its settings to flash 2 s after the last write): the buttons that talk to the
radio stay off for 3 s, and the log says not to switch it off until it's safe.

    python3 tests/test_flash_save_wait.py

Runs without Tk: the method is lifted out of outputProcessor.py with ast.
"""
import os, ast, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(os.path.dirname(HERE), "uBITX_Settings_Editor", "outputProcessor.py")

out = []
def case(name):
    def wrap(fn):
        try: fn(); out.append(f"PASS  {name}")
        except AssertionError as e: out.append(f"FAIL  {name}: {e}")
        except Exception as e: out.append(f"FAIL  {name}: {type(e).__name__}: {e}")
    return wrap

src = open(PATH).read()
tree = ast.parse(src)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "OutputProcessor")
fns = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}
consts = {t.id: ast.literal_eval(n.value) for n in cls.body if isinstance(n, ast.Assign)
          for t in n.targets if isinstance(t, ast.Name)}

class Button:
    def __init__(self, on=True): self.state = "normal" if on else "disabled"
    def instate(self, spec): return (self.state == "disabled") == ("disabled" in spec)
    def configure(self, state): self.state = state

class Log:
    def __init__(self): self.lines = []
    def println(self, tag, text): self.lines.append(text)
    def printerror(self, tag, text): self.lines.append(text)

def processor(reader_on=True, reset_on=True):
    assert "hold_for_flash_save" in fns, "no hold_for_flash_save"
    ns = {}
    exec(textwrap.dedent(ast.get_source_segment(src, fns["hold_for_flash_save"])), ns)
    P = type("P", (), {"hold_for_flash_save": ns["hold_for_flash_save"], **consts})
    p = P()
    p.actionButton = Button(); p.reset_uBITX_Button_WIDGET = Button(reset_on)
    p.readerObj = type("R", (), {})(); p.readerObj.actionButton = Button(reader_on)
    p.log = Log(); p.timers = []
    p.after = lambda ms, fn: p.timers.append((ms, fn))
    return p

@case("after a write: the radio's buttons off, and the log says not to switch off")
def _():
    p = processor()
    p.hold_for_flash_save()
    assert [b.state for b in (p.actionButton, p.reset_uBITX_Button_WIDGET, p.readerObj.actionButton)] \
        == ["disabled"] * 3
    assert "Don't switch it off" in p.log.lines[-1], p.log.lines

@case("3 seconds later: back on, and the log says it's safe")
def _():
    p = processor()
    p.hold_for_flash_save()
    assert len(p.timers) == 1 and p.timers[0][0] == 3000, p.timers
    p.timers[0][1]()
    assert [b.state for b in (p.actionButton, p.reset_uBITX_Button_WIDGET, p.readerObj.actionButton)] \
        == ["normal"] * 3
    assert "safe to switch it off" in p.log.lines[-1], p.log.lines

@case("a button that was off before stays off")
def _():
    p = processor(reader_on=False)
    p.hold_for_flash_save(); p.timers[0][1]()
    assert p.readerObj.actionButton.state == "disabled"
    assert p.actionButton.state == "normal"

@case("only after something was written")
def _():
    body = ast.get_source_segment(src, fns["processComPort"])
    written = body[body.index("if (cntWritten > 0):"):body.index("else:", body.index("if (cntWritten > 0):"))]
    assert "self.hold_for_flash_save()" in written, written

print("\n".join(out)); print(f"{sum(o.startswith('PASS') for o in out)} of {len(out)} passed")
