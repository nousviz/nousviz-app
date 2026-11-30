"""python -m nousviz_sdk.semantics score|check|inventory|build-comments <plugin-dir>"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import comments, inventory, load, score, validate


def _print_score(r: dict) -> None:
    print(f"Semantic score: {r['total']}/100  ({r['plugin']} {r['version']})")
    for i in r["items"]:
        mark = "✓" if i["got"] >= i["max"] else "·"
        print(f"  {mark} {i['area']:8} {i['got']:g}/{i['max']}  {i['why']}")
        for t in i["todo"][:5]:
            print(f"        → {t}")
        if len(i["todo"]) > 5:
            print(f"        → … and {len(i['todo']) - 5} more")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m nousviz_sdk.semantics",
                                 description="How well a plugin explains its data.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("score", "the 100-point score"), ("check", "every problem, with a fix"),
                       ("inventory", "everything the plugin says about its data, as JSON"),
                       ("build-comments", "Postgres COMMENT SQL and the datasets: block, from semantics.yaml")):
        p = sub.add_parser(name, help=text)
        p.add_argument("plugin", nargs="?", default=".")
        p.add_argument("--json", action="store_true")
    sub.choices["score"].add_argument("--min", type=int, default=None, help="exit 1 below this score")
    sub.choices["check"].add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    bc = sub.choices["build-comments"]
    bc.add_argument("--out", help="write the Postgres COMMENT SQL here (default: print it)")
    bc.add_argument("--down-out", help="write the matching down SQL here")
    bc.add_argument("--update-manifest", action="store_true", help="rewrite plugin.yaml's generated datasets: section")
    bc.add_argument("--check", action="store_true", help="exit 1 if --out or plugin.yaml would change")
    a = ap.parse_args(argv)

    root = Path(a.plugin).resolve()
    if not (root / "plugin.yaml").exists():
        print(f"nousviz_sdk.semantics: no plugin.yaml in {root}", file=sys.stderr)
        return 2
    files = load(root)

    if a.cmd == "score":
        r = score(files)
        print(json.dumps(r, indent=2)) if a.json else _print_score(r)
        return 1 if a.min is not None and r["total"] < a.min else 0

    if a.cmd == "check":
        problems = validate(files)
        errors = [p for p in problems if p["level"] == "error"]
        if a.json:
            print(json.dumps(problems, indent=2))
        else:
            for p in problems:
                where = f"{p['file']}: {p['path']}" if p["path"] else p["file"]
                print(f"{p['level']:7} {where}: {p['message']}" + (f"\n          → {p['fix']}" if p["fix"] else ""))
            print(f"{len(errors)} error(s), {len(problems) - len(errors)} warning(s)")
        return 1 if errors or (a.strict and problems) else 0

    if a.cmd == "inventory":
        print(json.dumps(inventory(files), indent=2, default=str))
        return 0

    # build-comments
    changed = False
    sql = comments.postgres_comments_sql(files)
    if a.out:
        out = Path(a.out)
        if not out.exists() or out.read_text() != sql:
            changed = True
            if not a.check:
                out.write_text(sql)
    elif not a.update_manifest and not a.check:
        print(sql, end="")
    if a.down_out and not a.check:
        Path(a.down_out).write_text(comments.postgres_comments_down_sql(files))
    if a.update_manifest or a.check:
        manifest = root / "plugin.yaml"
        before = manifest.read_text()
        after = comments.replace_datasets_section(before, comments.datasets_yaml(files))
        if after != before and (a.update_manifest or comments.DATASETS_START in before):
            changed = True
            if a.update_manifest and not a.check:
                manifest.write_text(after)
    if a.check and changed:
        print("build-comments: generated output is out of date; run without --check", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
