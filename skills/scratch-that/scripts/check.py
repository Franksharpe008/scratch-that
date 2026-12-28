# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf==7.4.2", "openpyxl==3.1.5", "defusedxml==0.7.1"]
# ///
"""Scratch That. Recheck the final files against the approved correction."""

import sys

_no_cache = sys.dont_write_bytecode
sys.dont_write_bytecode = True
import argparse
import functools
import json
import operator
import re
import time
import unicodedata
from decimal import Decimal, Inexact, localcontext
from pathlib import Path

from changes import Changes
from documents import load, normalize, read
from formulas import Unknown

# Keep the installed skill clean but allow normal bytecode caching of dependencies.
sys.dont_write_bytecode = _no_cache

HERE = Path(__file__).resolve().parents[1]
NUMBER = re.compile(r"-?\$?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def clean(value):
    return "".join(c if unicodedata.category(c)[0] != "C" else "?" for c in str(value))[
        :250
    ]


def number(raw):
    if isinstance(raw, Decimal):
        return raw
    s = str(raw).strip()
    if len(s) > 60 or not NUMBER.fullmatch(s):
        raise Unknown("not a plain number or US dollar amount")
    return Decimal(s.replace("$", "").replace(",", ""))


def string(x):
    return (
        isinstance(x, str)
        and bool(x.strip())
        and not any(unicodedata.category(c)[0] == "C" for c in x)
    )


def pairs(items):
    d = {}
    for k, v in items:
        require(k not in d, "duplicate JSON key " + k)
        d[k] = v
    return d


def parse(plan):
    require(
        isinstance(plan, dict)
        and set(plan) == {"version", "source", "facts", "checks"},
        "need version, source, facts and checks",
    )
    require(
        type(plan["version"]) is int
        and plan["version"] == 1
        and string(plan["source"]),
        "expected version 1 and an approval reference",
    )
    facts = plan["facts"]
    require(isinstance(facts, dict) and 1 <= len(facts) <= 200, "need 1 to 200 facts")
    values = {}
    old = {}
    roles = {}
    for key, rule in facts.items():
        require(string(key) and isinstance(rule, dict), "invalid fact")
        op = set(rule) - {"was"}
        require(
            len(op) == 1
            and op <= {"value", "text", "sum", "product", "keep", "keep_text"},
            f"invalid fact {key}",
        )
        mode = op.pop()
        v = rule[mode]
        if mode in ("sum", "product"):
            require(
                isinstance(v, list)
                and 2 <= len(v) <= 30
                and all(string(s) and isinstance(values.get(s), Decimal) for s in v),
                "calculation needs earlier numeric facts",
            )
            with localcontext() as ctx:
                ctx.traps[Inexact] = True
                values[key] = functools.reduce(
                    operator.add if mode == "sum" else operator.mul,
                    [values[s] for s in v],
                )
            roles[key] = "derived"
        elif mode in ("text", "keep_text"):
            require(string(v), "expected plain text")
            values[key] = normalize(v)
        else:
            values[key] = number(v)
        if "was" in rule:
            require(
                mode in ("text", "value"),
                "only a new value or text can have a former value",
            )
            if mode == "text":
                require(string(rule["was"]), "expected former text")
            old[key] = normalize(rule["was"]) if mode == "text" else number(rule["was"])
            require(old[key] != values[key], "former value equals new value")
            roles[key] = "changed"
        roles.setdefault(key, "protected" if mode.startswith("keep") else "expected")
    checks = plan["checks"]
    require(
        isinstance(checks, list) and 1 <= len(checks) <= 500, "need 1 to 500 checks"
    )
    seen = set()
    used = set()
    for spec in checks:
        require(
            isinstance(spec, dict)
            and all(string(spec.get(k)) for k in ("file", "fact")),
            "missing file or fact",
        )
        f = Path(spec["file"])
        require(
            not f.is_absolute()
            and ".." not in f.parts
            and "\\" not in spec["file"]
            and ":" not in spec["file"],
            "only relative paths below the plan are allowed",
        )
        require(spec["fact"] in values, "unknown fact")
        used.add(spec["fact"])
        ext = f.suffix.lower()
        extra = set(spec) - {"file", "fact"}
        if ext == ".xlsx":
            require(
                extra in ({"sheet", "cell"}, {"sheet", "cell", "guard"})
                and string(spec["sheet"])
                and string(spec["cell"]),
                "Excel needs sheet and cell",
            )
            match = spec.get("guard")
            if "guard" in spec:
                require(
                    isinstance(match, dict)
                    and match
                    and all(string(k) and string(v) for k, v in match.items()),
                    "invalid guard",
                )
        elif ext in (".csv", ".tsv"):
            require(
                extra == {"where", "column"}
                and string(spec["column"])
                and isinstance(spec["where"], dict)
                and spec["where"]
                and all(string(k) and string(v) for k, v in spec["where"].items()),
                "table needs where and column",
            )
        else:
            require(extra == {"label"} and string(spec["label"]), "expected label")
        ident = json.dumps(spec, sort_keys=True)
        require(ident not in seen, "duplicate check")
        seen.add(ident)
    required = {k for k in roles if roles[k] in ("protected", "changed")}
    require(
        not required - used, "missing checks for " + ", ".join(sorted(required - used))
    )
    return values, old, roles


def prepare(file, folder):
    require(file.stat().st_size < 1024 * 1024, "plan too large")
    raw = file.read_bytes()
    plan = json.loads(
        raw.decode("utf-8-sig"), object_pairs_hook=pairs, parse_float=Decimal
    )
    rules = parse(plan)
    root = folder.resolve() if folder else file.resolve().parent
    require(root.is_dir(), "document root must be a directory")
    return raw, plan, rules, root


def audit(plan, rules, root):
    values, old, roles = rules
    results = []
    # Inspect one document at a time. A missing input never counts as success.
    grouped = {}
    for check in plan["checks"]:
        grouped.setdefault(check["file"], []).append(check)
    for name, specs in grouped.items():
        problem = None
        doc = None
        try:
            path = (root / name).resolve()
            if not path.is_relative_to(root):
                raise Unknown("outside the correction folder")
            doc = load(path)
        except ImportError:
            problem = "reader missing, install requirements or run with uv"
        except Unknown as e:
            problem = str(e)
        except Exception as e:  # noqa: BLE001 - a reader failure must leave this evidence unverified
            problem = f"cannot read file ({type(e).__name__})"
        for spec in specs:
            key = spec["fact"]
            expected = values[key]
            r = {
                "file": name,
                "fact": key,
                "role": roles[key],
                "expected": str(expected),
                "status": "unverified",
            }
            if key in old:
                r["previous"] = str(old[key])
            results.append(r)
            if problem:
                r["reason"] = problem
                continue
            try:
                text = isinstance(expected, str)
                raw, loc, conflicts, formula = read(doc, spec, text)
                r["location"] = loc
                if formula:
                    r["formula"] = formula
                got = normalize(raw) if text else number(raw)
                r["actual"] = str(got)
                if not text:
                    with localcontext() as ctx:
                        ctx.traps[Inexact] = True
                        r["difference"] = str(got - expected)
                r["status"] = "pass" if got == expected and not conflicts else "fail"
                notes = []
                if got == old.get(key):
                    notes.append("previous value still present")
                if got != expected and roles[key] == "protected":
                    notes.append("protected value changed")
                if conflicts:
                    notes.append("cache conflict: " + ", ".join(conflicts[:4]))
                if notes:
                    r["reason"] = " | ".join(notes)
            except Unknown as e:
                r["reason"] = str(e)
            except Exception as e:  # noqa: BLE001 - a reader failure must leave this evidence unverified
                r["reason"] = f"cannot evaluate field ({type(e).__name__})"
    counts = {
        v: sum(r["status"] == v for r in results)
        for v in ("pass", "fail", "unverified")
    }
    code = 2 if counts["unverified"] else int(bool(counts["fail"]))
    return {
        "source": plan["source"],
        "checks": results,
        "counts": counts,
        "exit_code": code,
    }


def display(report):
    if "error" in report:
        print("INVALID PLAN  " + clean(report["error"]))
        return
    print("SCRATCH THAT  /  " + clean(report["source"]))
    for r in report["checks"]:
        print(
            f"{r['status'].upper():10} {clean(r['file'])}  {clean(r.get('location', ''))}  {clean(r['fact'])} ({r['role']})"
        )
        if "actual" in r:
            line = (
                "  expected " + clean(r["expected"]) + "  found " + clean(r["actual"])
            )
            if "difference" in r and Decimal(r["difference"]):
                line += f"  difference {Decimal(r['difference']):+f}"
            if "formula" in r:
                line += "  via " + clean(r["formula"])
            print(line)
        if r.get("reason"):
            print("  " + clean(r["reason"]))
    print(
        "{pass} passed | {fail} failed | {unverified} unverified".format(
            **report["counts"]
        )
    )


def emit(report, structured, stream=False):
    if structured:
        print(
            json.dumps(report, indent=None if stream else 2, ensure_ascii=True),
            flush=True,
        )
    else:
        display(report)
        sys.stdout.flush()


def stamp(path, root):
    try:
        real = path.resolve()
        if not real.is_relative_to(root):
            return "outside"
        info = real.stat()
        return (
            real,
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
            info.st_mode,
        )
    except (OSError, RuntimeError):
        return "missing"


def watch(file, raw, plan, rules, root, structured):
    # Keep the approved plan fixed and observe only its selected files.
    paths = [root / name for name in dict.fromkeys(c["file"] for c in plan["checks"])]

    def snapshot():
        require(
            file.stat().st_size == len(raw) and file.read_bytes() == raw,
            "plan changed, review it and restart",
        )
        return tuple(stamp(path, root) for path in paths)

    last = None
    monitor = Changes()
    try:
        while True:
            before = snapshot()
            if before != last:
                monitor.arm(file, paths, root)
                report = audit(plan, rules, root)
                if report["exit_code"] == 2 and last is not None:
                    # Give an in-place write time to settle. Do not emit a partial read.
                    time.sleep(0.03)
                    if before != snapshot():
                        continue
                    report = audit(plan, rules, root)
                if before != snapshot():
                    continue
                emit(report, structured, True)
                last = before
            monitor.wait()
    except KeyboardInterrupt:
        return 130
    finally:
        monitor.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("plan", nargs="?", type=Path)
    group.add_argument("--demo", choices=["stale", "fixed", "missing"])
    cli.add_argument(
        "--json", action="store_true", help="machine-readable report on stdout"
    )
    cli.add_argument(
        "--root", type=Path, help="document directory, defaults to the plan directory"
    )
    cli.add_argument(
        "--watch",
        action="store_true",
        help="recheck saved files in the foreground until Ctrl+C",
    )
    opt = cli.parse_args()
    try:
        path = opt.plan if opt.plan else HERE / "assets" / "demo" / (opt.demo + ".json")
        raw, plan, rules, root = prepare(path, opt.root)
        if opt.watch:
            return watch(path, raw, plan, rules, root, opt.json)
        report = audit(plan, rules, root)
    except (ValueError, ArithmeticError, OSError, RecursionError) as e:
        report = {"error": str(e), "exit_code": 2}
    emit(report, opt.json, opt.watch)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
