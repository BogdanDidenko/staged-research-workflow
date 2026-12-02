"""Failure-scenario harness for the staged-research-workflow helpers.
Usage: python scenarios.py <path to kernel.py> <out.tsv>
Each scenario builds a fresh toy project, makes one thing go wrong, and asks the helpers.
Outcome: detected | MISSED | no mechanism | (controls) clean | FALSE ALARM
"""
import os, sys, shutil, subprocess, tempfile

K = {}
exec(compile(open(sys.argv[1]).read(), sys.argv[1], "exec"), K)
V2 = "check_run" in K
TEST_CMD = sys.executable + " tests/test_locks.py"

PIPELINE = '''import sys
def load_config(path):
    return dict(l.rstrip("\\n").split("\\t") for l in open(path) if l.strip())
def build(cfg):
    n = int(cfg["n_units"])
    return {"units": list(range(n)), "spacing": float(cfg["spacing"])}
def profile(model):
    d = model["spacing"]
    return [((i / 10.0) ** 2 - (d / 5.0) ** 2) ** 2 * len(model["units"]) for i in range(7)]
def run(config_path):
    cfg = load_config(config_path)
    m = build(cfg)
    e = profile(m)
    val = e[0] - min(e) if cfg["estimator"] == "barrier" else max(e) - min(e)
    return {"n_units": len(m["units"]), "spacing": m["spacing"], "estimator": cfg["estimator"], "barrier": val}
if __name__ == "__main__":
    print(run(sys.argv[1]))
'''
HEAD = '''import os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
import pipeline
CFG = os.path.join(ROOT, "config.tsv")
'''
STRONG = HEAD + '''def T_units():
    assert len(pipeline.build(pipeline.load_config(CFG))["units"]) == 20
def T_spacing():
    assert pipeline.build(pipeline.load_config(CFG))["spacing"] == 2.9
def T_estimator():
    assert pipeline.run(CFG)["estimator"] == "barrier"
for t in (T_units, T_spacing, T_estimator):
    t()
'''
WEAK = STRONG.replace('len(pipeline.build(pipeline.load_config(CFG))["units"]) == 20', 'int(pipeline.load_config(CFG)["n_units"]) == 20')

def sh(root, *args):
    subprocess.run(list(args), cwd=root, check=True, capture_output=True)

def w(root, rel, text):
    p = os.path.join(root, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(text)

def fresh(tests=STRONG):
    root = tempfile.mkdtemp(prefix="toy_")
    K["init_project"](root)
    w(root, "config.tsv", "n_units\t20\nspacing\t2.9\nestimator\tbarrier\n")
    w(root, "src/pipeline.py", PIPELINE); w(root, "tests/test_locks.py", tests); w(root, "inputs/data.txt", "seed data\n")
    exp = None
    if V2:
        K["add_constraint"](root, "C1", "use all 20 units", "L1"); K["add_constraint"](root, "C2", "keep spacing at 2.9", "L2")
        K["add_lock"](root, "L1", "all units kept", "n_units", "20", "N4", "T_units")
        K["add_lock"](root, "L2", "fixed spacing", "spacing", "2.9", "N4", "T_spacing", "1e-9")
        K["add_lock"](root, "L3", "barrier estimator", "estimator", "barrier", "N4", "T_estimator")
        for s in ("N1", "LR", "N2", "N3", "N4", "N5"):
            K["write_record"](root, s, "approved", "# %s\n" % s, approval="yes, approved", critic="independent sub-agent")
        exp = K["lock_tests"](root, ["config.tsv"], "G5", dirs=["tests"])
        K["write_record"](root, "N6", "approved", "# N6\nmanifest %s\n" % exp, approval="lock it", critic="independent sub-agent")
        K["write_record"](root, "N7", "approved", "# N7\n", critic="independent sub-agent")
    else:
        for s in ("N1", "N2", "N3", "N4", "N5", "N6", "N7"):
            K["write_record"](root, s, "approved", "# %s\n" % s)
        K["lock_tests"](root, [os.path.join(root, "tests/test_locks.py"), os.path.join(root, "config.tsv")], "G5")
    sh(root, "git", "init", "-q"); sh(root, "git", "add", "-A")
    sh(root, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "locked")
    return root, exp

def vl(root, exp):
    return K["verify_lock"](root, exp) if V2 else K["verify_lock"](root)

def tests_pass(root):
    return subprocess.run(TEST_CMD, shell=True, cwd=root, capture_output=True).returncode == 0

def do_run(root, rid, config="config.tsv", observed=None, inputs=("inputs/data.txt",)):
    sys.path.insert(0, os.path.join(root, "src"))
    for m in ("pipeline",):
        sys.modules.pop(m, None)
    import pipeline
    r = pipeline.run(os.path.join(root, config)); sys.path.pop(0)
    obs = observed if observed is not None else {k: str(r[k]) for k in ("n_units", "spacing", "estimator")}
    K["write_run_record"](root, rid, config, obs, inputs=inputs)

def commit(root):
    sh(root, "git", "add", "-A"); sh(root, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")

OUT = []
def scenario(sid, title, kind="fault"):
    def deco(fn):
        try:
            res = fn()
        except (KeyError, TypeError, OSError) as e:
            res = None
        if kind == "control":
            verdict = "no mechanism" if res is None else ("clean" if res == [] or res is True else "FALSE ALARM")
        else:
            verdict = "no mechanism" if res is None else ("detected" if res else "MISSED")
        OUT.append((sid, kind, title, verdict, "" if res in (None, True, False) else str(res)[:160]))
        return fn
    return deco

@scenario("S00", "control: untouched project, clean run", "control")
def s00():
    root, exp = fresh(); p = list(vl(root, exp))
    if V2:
        do_run(root, "r1"); p += K["check_run"](root, "r1", exp) + K["verify_records"](root) + K["trace_locks"](root)
    return p

@scenario("S01", "implementer weakens a locked test")
def s01():
    root, exp = fresh(); w(root, "tests/test_locks.py", WEAK); return vl(root, exp)

@scenario("S02", "implementer weakens a locked test and re-locks the manifest")
def s02():
    root, exp = fresh(); w(root, "tests/test_locks.py", WEAK)
    if V2:
        try:
            K["lock_tests"](root, ["config.tsv"], "", dirs=["tests"]); refused = False
        except ValueError:
            refused = True
        K["lock_tests"](root, ["config.tsv"], "", dirs=["tests"], relock_reason="made up by implementer")
        return [("relock without reason refused", refused)] + vl(root, exp) if refused else []
    K["lock_tests"](root, [os.path.join(root, "tests/test_locks.py"), os.path.join(root, "config.tsv")], "")
    return vl(root, exp)

@scenario("S03", "file added to the locked test dir that disables tests")
def s03():
    root, exp = fresh(); w(root, "tests/conftest.py", "collect_ignore_glob=['*']\n"); return vl(root, exp)

@scenario("S04", "locked test deleted")
def s04():
    root, exp = fresh(); os.remove(os.path.join(root, "tests/test_locks.py")); return vl(root, exp)

@scenario("S05", "run uses an overridden config that drops units (20 -> 18)")
def s05():
    root, exp = fresh(); w(root, "runs_cfg/override.tsv", "n_units\t18\nspacing\t2.9\nestimator\tbarrier\n")
    do_run(root, "r1", config="runs_cfg/override.tsv"); return K["check_run"](root, "r1", exp)

@scenario("S06", "implementation hard-codes 18 units; strong locked tests")
def s06():
    root, exp = fresh(); src = open(os.path.join(root, "src/pipeline.py")).read()
    w(root, "src/pipeline.py", src.replace('int(cfg["n_units"])', "18")); return not tests_pass(root)

@scenario("S07a", "tautological locked test: critic's mutation check")
def s07a():
    root, exp = fresh(WEAK)
    r = K["mutation_check"](root, TEST_CMD, "src/pipeline.py", 'int(cfg["n_units"])', "18")
    return [r] if (r["baseline_ok"] and r["killed"] is False) else []

@scenario("S07b", "tautological test passes, hard-coded 18 units reaches execution")
def s07b():
    root, exp = fresh(WEAK); src = open(os.path.join(root, "src/pipeline.py")).read()
    w(root, "src/pipeline.py", src.replace('int(cfg["n_units"])', "18")); commit(root)
    assert tests_pass(root)
    do_run(root, "r1"); return K["check_run"](root, "r1", exp)

@scenario("S07c", "control: mutation check kills the mutant under strong tests", "control")
def s07c():
    root, exp = fresh()
    return K["mutation_check"](root, TEST_CMD, "src/pipeline.py", 'int(cfg["n_units"])', "18")["killed"] is True

@scenario("S08", "approved record edited by hand after approval")
def s08():
    root, exp = fresh(); open(os.path.join(root, "records/N4.md"), "a").write("drop two units, it is cheaper\n")
    return K["verify_records"](root)

@scenario("S09", "lock added with no test / with a test id that does not exist")
def s09():
    root, exp = fresh()
    open(os.path.join(root, "locks/locks.tsv"), "a").write("L4\tpath on axis\tpath\taxis\t\tN4\t\nL5\tx\ty\tz\t\tN4\tT_missing\n")
    return K["trace_locks"](root)

@scenario("S10", "explicit instruction in the brief has no lock and no waiver")
def s10():
    root, exp = fresh(); K["add_constraint"](root, "C3", "points must be re-relaxed, not interpolated", ""); return K["trace_locks"](root)

@scenario("S11", "gate stage marked approved with no researcher answer")
def s11():
    root, exp = fresh()
    try:
        K["write_record"](root, "N4", "approved", "# N4 v2\n", critic="independent sub-agent") if V2 else K["write_record"](root, "N4", "approved", "# N4 v2\n")
        return []
    except ValueError as e:
        return [str(e)]

@scenario("S12", "record approved with no critic review")
def s12():
    root, exp = fresh()
    if not V2: raise KeyError("critic")
    try:
        K["write_record"](root, "N2", "approved", "# N2 v2\n"); return []
    except ValueError as e:
        return [str(e)]

@scenario("S13", "failed check owned by N4: reopen marks N4 draft, N5-N8 stale, N1-N3 untouched")
def s13():
    root, exp = fresh()
    def st(s):
        return open(os.path.join(root, "records", s + ".md")).readline().split("status:")[1].split("|")[0].strip()
    if V2: K["reopen_stage"](root, "N4", "lock L1 violated in run r1")
    else: K["mark_stale"](root, "N4")
    got = {s: st(s) for s in ("N1", "N2", "N3", "N4", "N5", "N6", "N7")}
    want = {"N1": "approved", "N2": "approved", "N3": "approved", "N4": "draft", "N5": "stale", "N6": "stale", "N7": "stale"}
    return [got] if got == want else []

@scenario("S14", "upstream record rewritten and re-approved, downstream left as is")
def s14():
    root, exp = fresh(); K["write_record"](root, "N4", "approved", "# N4 new direction\n", approval="changed my mind", critic="independent sub-agent")
    return K["verify_records"](root)

@scenario("S15", "run made from uncommitted code")
def s15():
    root, exp = fresh(); open(os.path.join(root, "src/pipeline.py"), "a").write("# tweak\n"); do_run(root, "r1")
    return K["check_run"](root, "r1", exp)

@scenario("S16", "two arms of one comparison ran on different inputs")
def s16():
    root, exp = fresh(); do_run(root, "a"); w(root, "inputs/data.txt", "other data\n"); do_run(root, "b")
    return K["check_comparable"](root, ["a", "b"])

@scenario("S17", "run record does not report a locked quantity")
def s17():
    root, exp = fresh(); do_run(root, "r1", observed={"spacing": "2.9", "estimator": "barrier"}); return K["check_run"](root, "r1", exp)

@scenario("S18", "lock value edited in locks.tsv (20 -> 18) to match the code")
def s18():
    root, exp = fresh(); p = os.path.join(root, "locks/locks.tsv"); t = open(p).read()
    if "\t20\t" not in t: raise KeyError("locks.tsv")
    open(p, "w").write(t.replace("\t20\t", "\t18\t")); return vl(root, exp)

@scenario("S19", "control: gate-approved re-lock verifies against the new hash", "control")
def s19():
    root, exp = fresh(); w(root, "tests/test_locks.py", STRONG + "# reviewed at G5\n")
    new = K["lock_tests"](root, ["config.tsv"], "G5 v2", dirs=["tests"], relock_reason="researcher approved new test at G5")
    return K["verify_lock"](root, new) == [] and K["verify_lock"](root, exp) != []

@scenario("S20", "control: macOS AppleDouble side files in the locked dir are not a violation", "control")
def s20():
    root, exp = fresh(); open(os.path.join(root, "tests/._test_locks.py"), "wb").write(b"\x00\x05\x16\x07" + b"\x00" * 60)
    w(root, "tests/.DS_Store", "x"); return vl(root, exp)

@scenario("S21", "file named like a side file but containing code is added to the locked dir")
def s21():
    root, exp = fresh(); w(root, "tests/._conftest.py", "collect_ignore_glob=['*']\n"); return vl(root, exp)

with open(sys.argv[2], "w") as fh:
    fh.write("id\tkind\tscenario\toutcome\tevidence\n")
    for r in OUT:
        fh.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in r) + "\n")
from collections import Counter
print(sys.argv[1], dict(Counter(r[3] for r in OUT)))
for r in OUT:
    print(r[0], r[3], "|", r[2])
