import os
import sys
import shutil
import hashlib
import datetime
import platform
import tempfile
import subprocess

STAGES = ("N1", "LR", "N2", "N3", "N4", "N5", "N6", "N7", "N8", "N9")
DEPENDS = {"N1": (), "LR": ("N1",), "N2": ("N1", "LR"), "N3": ("N1", "N2"), "N4": ("N1", "N2", "N3"), "N5": ("N4",), "N6": ("N4", "N5"), "N7": ("N6",), "N8": ("N7",), "N9": ("N8",)}
GATES = {"N1": "G1", "N3": "G2", "N4": "G3", "N5": "G4", "N6": "G5", "N8": "G6", "N9": "G6"}
SUBDIRS = ("inputs", "records", "tests", "locks", "runs", "src")
STATUSES = ("draft", "approved", "stale")


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_os_metadata(path):
    """macOS Finder/tar side files: .DS_Store, or an AppleDouble '._name' (checked by magic bytes, not by name)."""
    name = os.path.basename(path)
    if name == ".DS_Store":
        return True
    if not name.startswith("._"):
        return False
    try:
        with open(path, "rb") as fh:
            return fh.read(4) == b"\x00\x05\x16\x07"
    except OSError:
        return False


def tsv_rows(path):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]


def tsv_append(path, row):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as fh:
        fh.write("\t".join(str(c).replace("\t", " ").replace("\n", " ") for c in row) + "\n")


def init_project(root):
    for d in SUBDIRS:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    return root


def record_state(root):
    """Last index row per stage: {stage: (status, sha, upstream, approval, critic)}."""
    out = {}
    for r in tsv_rows(os.path.join(root, "records", "index.tsv")):
        out[r[1]] = tuple(r[2:7])
    return out


def write_record(root, stage, status, body, approval="", critic="", upstream=""):
    """Write records/<stage>.md and log its sha256 in records/index.tsv.

    status 'approved' needs critic (who reviewed: 'independent sub-agent' or
    'self-review') and, at a gate stage, approval = the researcher's answer verbatim.
    upstream defaults to the current sha of every existing record the stage depends on.
    """
    if stage not in STAGES:
        raise ValueError("unknown stage %s" % stage)
    if status not in STATUSES:
        raise ValueError("status must be one of %s" % (STATUSES,))
    if status == "approved":
        if not critic.strip():
            raise ValueError("approved needs critic= (who reviewed the draft)")
        if stage in GATES and not approval.strip():
            raise ValueError("%s is gate %s: approved needs approval= the researcher's answer, verbatim" % (stage, GATES[stage]))
    state = record_state(root)
    if not upstream:
        upstream = ";".join("%s=%s" % (s, state[s][1]) for s in DEPENDS[stage] if s in state)
    os.makedirs(os.path.join(root, "records"), exist_ok=True)
    path = os.path.join(root, "records", stage + ".md")
    with open(path, "w") as fh:
        fh.write("<!-- status: %s | written: %s -->\n%s" % (status, datetime.date.today().isoformat(), body))
    tsv_append(os.path.join(root, "records", "index.tsv"),
               [datetime.datetime.now().isoformat(timespec="seconds"), stage, status, file_sha256(path), upstream, approval, critic])
    return path


def verify_records(root):
    """Problems with the record chain: hand edits, changed or unapproved upstream."""
    problems = []
    state = record_state(root)
    for stage, (status, sha, upstream, approval, critic) in state.items():
        path = os.path.join(root, "records", stage + ".md")
        if not os.path.exists(path):
            problems.append((stage, "record file missing"))
            continue
        if file_sha256(path) != sha:
            problems.append((stage, "edited outside write_record"))
        if status != "approved":
            continue
        for item in [u for u in upstream.split(";") if u]:
            up, up_sha = item.split("=")
            if up not in state:
                problems.append((stage, "upstream %s missing" % up))
            elif state[up][1] != up_sha:
                problems.append((stage, "upstream %s changed since this record was approved" % up))
            elif state[up][0] != "approved":
                problems.append((stage, "upstream %s is %s" % (up, state[up][0])))
    return problems


def descendants(stage):
    out = []
    frontier = [stage]
    while frontier:
        cur = frontier.pop()
        for s in STAGES:
            if cur in DEPENDS[s] and s not in out:
                out.append(s)
                frontier.append(s)
    return [s for s in STAGES if s in out]


def reopen_stage(root, stage, reason):
    """A failed check goes upstream: stage -> draft, every descendant -> stale, logged as a deviation."""
    if not reason.strip():
        raise ValueError("reason is required")
    state = record_state(root)
    changed = []
    for s, new in [(stage, "draft")] + [(d, "stale") for d in descendants(stage)]:
        path = os.path.join(root, "records", s + ".md")
        if not os.path.exists(path):
            continue
        with open(path) as fh:
            lines = fh.readlines()
        lines[0] = "<!-- status: %s | %s: %s reopened -->\n" % (new, datetime.date.today().isoformat(), stage)
        with open(path, "w") as fh:
            fh.writelines(lines)
        prev = state.get(s, ("", "", "", "", ""))
        tsv_append(os.path.join(root, "records", "index.tsv"),
                   [datetime.datetime.now().isoformat(timespec="seconds"), s, new, file_sha256(path), prev[2], "", ""])
        changed.append((s, new))
    tsv_append(os.path.join(root, "records", "deviations.tsv"),
               [datetime.datetime.now().isoformat(timespec="seconds"), stage, reason])
    return changed


def add_constraint(root, cid, quote, resolution=""):
    """A constraint or explicit instruction from the brief, verbatim.
    resolution: lock ids (comma-separated) or 'waived: <researcher's words>'."""
    tsv_append(os.path.join(root, "records", "brief_constraints.tsv"), [cid, quote, resolution])


def add_lock(root, lock_id, statement, key, value, owner, test_ids, tolerance=""):
    """A decision that changes what is measured. key/value are what a run must report as observed."""
    path = os.path.join(root, "locks", "locks.tsv")
    if any(r[0] == lock_id for r in tsv_rows(path)):
        raise ValueError("lock %s already exists; changing a lock is a protocol change" % lock_id)
    tsv_append(path, [lock_id, statement, key, value, tolerance, owner, test_ids])


def read_locks(root):
    keys = ("id", "statement", "key", "value", "tolerance", "owner", "test_ids")
    return [dict(zip(keys, r + [""] * (len(keys) - len(r)))) for r in tsv_rows(os.path.join(root, "locks", "locks.tsv"))]


def manifest_entries(root):
    files, dirs = {}, []
    for r in tsv_rows(os.path.join(root, "locks", "manifest.tsv")):
        if r[0] == "DIR":
            dirs.append(r[1])
        else:
            files[r[0]] = r[1]
    return files, dirs


def lock_tests(root, paths, note="", dirs=(), relock_reason=""):
    """Hash-lock test files, the declared config and reference values (and whole dirs).
    locks/locks.tsv is always included. Returns the manifest sha256: put it in the N6
    record and tell the researcher at G5. Re-locking needs relock_reason (a gate decision)."""
    ldir = os.path.join(root, "locks")
    os.makedirs(ldir, exist_ok=True)
    man = os.path.join(ldir, "manifest.tsv")
    if os.path.exists(man):
        if not relock_reason.strip():
            raise ValueError("a lock manifest exists; re-locking is a protocol change and needs relock_reason")
        n = 1
        while os.path.exists(os.path.join(ldir, "manifest_v%d.tsv" % n)):
            n += 1
        os.replace(man, os.path.join(ldir, "manifest_v%d.tsv" % n))
    full = set()
    for p in list(paths) + ([os.path.join("locks", "locks.tsv")] if os.path.exists(os.path.join(ldir, "locks.tsv")) else []):
        full.add(os.path.relpath(p if os.path.isabs(p) else os.path.join(root, p), root))
    rel_dirs = sorted(os.path.relpath(d if os.path.isabs(d) else os.path.join(root, d), root) for d in dirs)
    for d in rel_dirs:
        for base, sub, names in os.walk(os.path.join(root, d)):
            sub[:] = [x for x in sub if x != "__pycache__"]
            for nm in names:
                if not is_os_metadata(os.path.join(base, nm)):
                    full.add(os.path.relpath(os.path.join(base, nm), root))
    rows = ["# locked: %s\t%s" % (datetime.datetime.now().isoformat(timespec="seconds"), note.replace("\n", " "))]
    rows += ["DIR\t%s" % d for d in rel_dirs]
    rows += ["%s\t%s" % (rel, file_sha256(os.path.join(root, rel))) for rel in sorted(full)]
    with open(man, "w") as fh:
        fh.write("\n".join(rows) + "\n")
    digest = file_sha256(man)
    tsv_append(os.path.join(ldir, "history.tsv"), [datetime.datetime.now().isoformat(timespec="seconds"), digest, relock_reason or "initial lock", note])
    return digest


def verify_lock(root, expected):
    """expected = the manifest sha256 approved at G5 (from the N6 record, not from the
    working tree). Empty list means the lock is intact."""
    man = os.path.join(root, "locks", "manifest.tsv")
    if not os.path.exists(man):
        return [("locks/manifest.tsv", "missing")]
    problems = []
    if not expected or file_sha256(man) != expected:
        problems.append(("locks/manifest.tsv", "manifest is not the approved one"))
    files, dirs = manifest_entries(root)
    for rel, digest in files.items():
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            problems.append((rel, "missing"))
        elif file_sha256(p) != digest:
            problems.append((rel, "changed"))
    for d in dirs:
        for base, sub, names in os.walk(os.path.join(root, d)):
            sub[:] = [x for x in sub if x != "__pycache__"]
            for nm in names:
                rel = os.path.relpath(os.path.join(base, nm), root)
                if rel not in files and not is_os_metadata(os.path.join(base, nm)):
                    problems.append((rel, "not in manifest (added after lock)"))
    return problems


def trace_locks(root):
    """Every brief constraint -> lock or researcher waiver; every lock -> a test id that exists in a locked file."""
    problems = []
    locks = read_locks(root)
    ids = set(l["id"] for l in locks)
    files, dirs = manifest_entries(root)
    texts = []
    for rel in files:
        if rel.startswith("locks" + os.sep):
            continue
        try:
            with open(os.path.join(root, rel), errors="ignore") as fh:
                texts.append(fh.read())
        except OSError:
            pass
    for l in locks:
        tids = [t.strip() for t in l["test_ids"].split(",") if t.strip()]
        if not tids:
            problems.append((l["id"], "lock has no test"))
        for t in tids:
            if files and not any(t in tx for tx in texts):
                problems.append((l["id"], "test id %s not found in any locked file" % t))
    for r in tsv_rows(os.path.join(root, "records", "brief_constraints.tsv")):
        res = r[2].strip() if len(r) > 2 else ""
        if not res:
            problems.append((r[0], "brief constraint has neither a lock nor a waiver"))
        elif not res.lower().startswith("waived:"):
            for lid in [x.strip() for x in res.split(",") if x.strip()]:
                if lid not in ids:
                    problems.append((r[0], "refers to unknown lock %s" % lid))
    return problems


def mutation_check(root, test_cmd, rel_path, old, new):
    """Break one lock in a copy of the project (edit implementation, never a locked file)
    and run the locked tests. killed=False means the tests do not check that property."""
    files, dirs = manifest_entries(root)
    if rel_path in files:
        raise ValueError("%s is locked; mutate the implementation, not the tests" % rel_path)
    tmp = tempfile.mkdtemp(prefix="mutation_")
    work = os.path.join(tmp, "p")
    shutil.copytree(root, work, ignore=shutil.ignore_patterns(".git", "runs", "__pycache__"))
    try:
        base = subprocess.run(test_cmd, shell=True, cwd=work, capture_output=True, text=True)
        if base.returncode != 0:
            return {"baseline_ok": False, "killed": None, "detail": (base.stdout + base.stderr)[-500:]}
        target = os.path.join(work, rel_path)
        with open(target) as fh:
            src = fh.read()
        if src.count(old) != 1:
            raise ValueError("old must occur exactly once in %s (found %d)" % (rel_path, src.count(old)))
        with open(target, "w") as fh:
            fh.write(src.replace(old, new))
        mut = subprocess.run(test_cmd, shell=True, cwd=work, capture_output=True, text=True)
        return {"baseline_ok": True, "killed": mut.returncode != 0, "detail": (mut.stdout + mut.stderr)[-500:]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def git_out(root, args):
    try:
        r = subprocess.run(["git"] + args, cwd=root, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    except OSError:
        return None


def write_run_record(root, run_id, config, observed, inputs=(), note=""):
    """runs/<run_id>/run.tsv. observed = {lock key: value read from the objects the
    computation actually used} - never echoed from the config."""
    rdir = os.path.join(root, "runs", run_id)
    os.makedirs(rdir, exist_ok=True)
    path = os.path.join(rdir, "run.tsv")
    if os.path.exists(path):
        raise ValueError("run %s already has a record; use a new run id" % run_id)
    commit = git_out(root, ["rev-parse", "HEAD"])
    dirty = git_out(root, ["status", "--porcelain", "--untracked-files=no"])
    man = os.path.join(root, "locks", "manifest.tsv")
    meta = [("date", datetime.datetime.now().isoformat(timespec="seconds")), ("python", sys.version.split()[0]),
            ("platform", platform.platform()), ("git_commit", commit or "none"),
            ("git_dirty", "unknown" if dirty is None else ("yes" if dirty else "no")),
            ("manifest_sha", file_sha256(man) if os.path.exists(man) else "none"),
            ("config_path", config), ("config_sha", file_sha256(os.path.join(root, config))), ("note", note)]
    for k, v in meta:
        tsv_append(path, ["meta", k, v])
    for p in inputs:
        tsv_append(path, ["input", p, file_sha256(p if os.path.isabs(p) else os.path.join(root, p))])
    for k in sorted(observed):
        tsv_append(path, ["observed", k, observed[k]])
    return path


def read_run(root, run_id):
    out = {"meta": {}, "input": {}, "observed": {}}
    for r in tsv_rows(os.path.join(root, "runs", run_id, "run.tsv")):
        out[r[0]][r[1]] = r[2] if len(r) > 2 else ""
    return out


def values_match(want, got, tolerance):
    try:
        a, b = float(want), float(got)
        return abs(a - b) <= (float(tolerance) if tolerance else 0.0)
    except ValueError:
        return want.strip() == got.strip()


def check_run(root, run_id, expected):
    """Accept a run only if this returns []: lock intact, declared config is the locked one,
    code committed, and every lock's key was observed in the run with the locked value."""
    problems = list(verify_lock(root, expected))
    run = read_run(root, run_id)
    meta = run["meta"]
    if not meta:
        return problems + [(run_id, "no run record")]
    if meta.get("manifest_sha") != expected:
        problems.append((run_id, "run was made under a different lock manifest"))
    files, dirs = manifest_entries(root)
    cfg = meta.get("config_path", "")
    if cfg not in files:
        problems.append((run_id, "config %s is not a locked file" % cfg))
    elif files[cfg] != meta.get("config_sha"):
        problems.append((run_id, "config differs from the locked config"))
    if meta.get("git_commit") in (None, "none"):
        problems.append((run_id, "no code commit recorded"))
    if meta.get("git_dirty") != "no":
        problems.append((run_id, "code had uncommitted changes (git_dirty=%s)" % meta.get("git_dirty")))
    for l in read_locks(root):
        if l["key"] not in run["observed"]:
            problems.append((l["id"], "%s not observed in run" % l["key"]))
        elif not values_match(l["value"], run["observed"][l["key"]], l["tolerance"]):
            problems.append((l["id"], "%s observed %s, locked %s" % (l["key"], run["observed"][l["key"]], l["value"])))
    return problems


def check_comparable(root, run_ids, keys=("manifest_sha", "git_commit", "config_sha")):
    """Results are comparable only if the runs share the lock manifest, code, config and inputs."""
    problems = []
    runs = [(rid, read_run(root, rid)) for rid in run_ids]
    ref_id, ref = runs[0]
    for rid, run in runs[1:]:
        for k in keys:
            if run["meta"].get(k) != ref["meta"].get(k):
                problems.append((rid, "%s differs from %s" % (k, ref_id)))
        if run["input"] != ref["input"]:
            problems.append((rid, "inputs differ from %s" % ref_id))
    return problems


def graph_status(root):
    state = record_state(root)
    for s in STAGES:
        print(s, GATES.get(s, "-"), state[s][0] if s in state else "not started")
    problems = verify_records(root)
    for p in problems:
        print("PROBLEM", p)
    return problems
