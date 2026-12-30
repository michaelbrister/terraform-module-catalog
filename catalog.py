import argparse
from collections import Counter
import json
from pathlib import Path
import re

from discover import CLOUDS, TAG, discover, latest, local


def analyze(rows):
    released = {n for n, r in rows.items() if r["version"]}
    levels = {n: 0 for n in released}
    # Advance one layer at a time. Cycles and absent dependencies stay unresolved.
    while True:
        layer = {n: 1 + max((levels[d] for d in r["deps"]), default=0)
                 for n, r in rows.items() if n not in levels and r["deps"].keys() <= levels.keys()}
        if not layer:
            break
        levels.update(layer)
    for n, r in rows.items():
        deps = r["deps"]
        r["wave"] = levels.get(n)
        r["blocked_by"] = sorted(deps.keys() - released)
        r["used_by"] = sorted(k for k, v in rows.items() if n in v["deps"])
        r["changes"] = {}
        for d, pin in deps.items():
            target = rows.get(d, {}).get("version")
            if pin == "local" or not (TAG.fullmatch(pin) or re.fullmatch("[a-f0-9]{40}", pin)):
                r["changes"][d] = "pin " + (target or "after release")
            elif target and TAG.fullmatch(pin) and latest([pin, target]) != pin:
                r["changes"][d] = "upgrade to " + target
        if n in released:
            status = "Released"
        elif r["blocked_by"]:
            status = "Blocked"
        elif r["changes"]:
            status = "Needs pins"
        else:
            status = "Ready for checks"
        r["status"] = status
    return rows


def reports(rows, out):
    write_reports(rows, out, "All clouds")
    for provider, label in CLOUDS.items():
        selected = {k: r for k, r in rows.items() if r["provider"] == provider}
        write_reports(selected, out / provider, label)
    page = Path(__file__).with_name("template.html").read_text()
    data = sorted(rows.values(), key=lambda r: r["id"])
    page = page.replace("{{clouds}}", json.dumps(CLOUDS))
    (out / "index.html").write_text(page.replace("{{data}}", json.dumps(data).replace("<", r"\u003c")))
    print(len(data), dict(Counter(r["status"] for r in data)))


def write_reports(rows, out, label):
    out.mkdir(parents=True, exist_ok=True)
    data = sorted(rows.values(), key=lambda r: (r["category"], r["id"]))
    (out/"modules.json").write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
    counts = Counter(r["status"] for r in data)
    index = [f"# Terraform module catalog · {label}", "", " · ".join(f"{k} {v}" for k,v in sorted(counts.items())),
             "", ("[Search catalog](index.html)" if label == "All clouds" else f"[Search catalog](../index.html#{out.name})") + " · [Dependencies](dependencies.md) · [Release readiness](readiness.md) · [Coverage](coverage.md)", ""]
    graph = ["# Dependencies", "", "Arrows point from consumer to dependency. The table shows direct reverse dependencies.", "",
             "| Module | Used by |", "|---|---|"]
    edges = []
    changes = ["# Dependency updates", "", "| Module | Dependency | Current | Action |", "|---|---|---|---|"]
    coverage = ["# Configuration coverage", "", "Presence in the current source tree, independent of CI outcome.", "",
                "| Standard | Present | Missing |", "|---|---|---|"]
    for check in (data[0]["checks"] if data else []):
        missing = sorted(r["id"] for r in data if not r["checks"][check])
        coverage.append(f"| {check} | {len(data)-len(missing)}/{len(data)} | {', '.join(missing) or '—'} |")
    previous = None
    for r in data:
        n = r["id"]
        if previous != r["category"]:
            previous = r["category"]
            index.extend(["", "## "+previous, "", "| Module | Release | CI | Dependencies | Status |", "|---|---|---|---|---|"])
        link = f"[{n}]({r['repo']})" if r["repo"] else n
        index.append(f"| {link} | {r['version'] or '—'} | {r['ci']} | {len(r['deps'])} | {r['status']} |")
        graph.append(f"| {n} | {', '.join(r['used_by']) or '—'} |")
        for d in r["deps"]:
            edges.append(f'    m_{n.replace("-", "_").replace("/", "__")}["{n}"] --> m_{d.replace("-", "_").replace("/", "__")}["{d}"]')
        for d, change in r["changes"].items():
            changes.append(f"| {n} | {d} | {r['deps'][d]} | {change} |")
    if edges:
        graph.extend(["", "```mermaid", "flowchart LR", *edges, "```"])
    ready = ["# Release readiness", "", "Each wave assumes the earlier releases succeeded. Run CI and clean consumer validation before approval.",
             "", "[Dependency updates](updates.md)", "", "| Wave | Module | State | Missing releases |", "|---|---|---|---|"]
    for r in sorted(data, key=lambda r: (r["wave"] or 999, -len(r["used_by"]), r["id"])):
        if not r["version"]:
            ready.append(f"| {r['wave'] or 'unresolved'} | {r['id']} | {r['status']} | {', '.join(r['blocked_by']) or '—'} |")
    if len(ready) == 8:
        ready.append("| — | No pending modules | — | — |")
    if len(changes) == 4:
        changes.append("| — | — | — | No changes identified |")
    for filename, lines in [("README", index), ("readiness", ready), ("coverage", coverage),
                            ("dependencies", graph), ("updates", changes)]:
        (out/(filename+".md")).write_text("\n".join(lines)+"\n")


def public(rows):
    visible = {n: r for n, r in rows.items() if r["version"]}
    for row in visible.values():
        for key in ("deps", "release_deps"):
            row[key] = {n: pin for n, pin in row[key].items() if n in visible}
    return visible


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    if args.snapshot and not args.workspace:
        parser.error("Snapshots are for local inventory only")
    rows = json.loads(args.snapshot.read_text()) if args.snapshot else discover()
    if args.workspace:
        rows = local(args.workspace, rows)
    else:
        rows = public(rows)
    if not rows:
        raise SystemExit("No modules found")
    reports(analyze(rows), Path("local" if args.workspace else "site"))
