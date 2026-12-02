"""Run native Beemo regressions and measure the selected lecture fixture."""

import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import time

from setup import CLIENT, INSTALL, NODE, PYTHON, TOOLS


def command(args, cwd, env):
    result = subprocess.run(args, cwd=cwd, env=env)
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="also run checkout-wide Python discovery")
    parser.add_argument("--live", action="store_true", help="also query the configured foreground through Pi")
    parser.add_argument("--browser", action="store_true", help="exercise a live typed turn in headless Chrome")
    parser.add_argument("--host-fixtures", action="store_true",
                        help="run the same bundled tests using this host Python and Node")
    parser.add_argument("--source", type=Path, help="already indexed local lecture fixture root")
    parser.add_argument("--cache", type=Path, help="existing local index directory")
    args = parser.parse_args()
    python, node, install = PYTHON, NODE, INSTALL
    source, cache = CLIENT / ".local/lecture-source", TOOLS / "lecture-index"
    if args.host_fixtures:
        if not args.source or not args.cache or not args.source.exists() or not args.cache.is_dir():
            parser.error("provide --source and --cache for an existing indexed lecture collection")
        executable = shutil.which("node")
        if not executable:
            parser.error("host fixtures require Node on PATH")
        python, node, install = Path(sys.executable), Path(executable), CLIENT / "beemo/runtime"
        source, cache = args.source.resolve(), args.cache.resolve()
    if not python.exists() or not node.exists():
        parser.exit(2, "Run beemo/setup.py --setup-only first.\n")
    env = {**os.environ, "VOICECHAT_PYTHON":str(python), "ME3_NODE":str(node), "PYTHONIOENCODING":"utf-8",
           "ME3_LECTURE_SOURCE":str(source),
           "ME3_LECTURE_CACHE":str(cache)}
    commands = [
        ([python,"-m","unittest","discover","-s","tests","-v"], install),
        ([node,"--test",*sorted((install / "tests").glob("*.test.mjs"))], install),
        ([python,"-m","unittest","tests.test_beemo_files_v1","tests.test_lecture_match_v1",
          "tests.test_file_collection_v1","tests.test_core"], CLIENT),
        ([node,"--test","--test-skip-pattern=BMO startup preserves the installed tools",
          "tests/bmo_lectures.test.mjs"], CLIENT),
    ]
    if args.full:
        commands.append(([python,"-m","unittest","discover","-s","tests","-v"], CLIENT))
    passed = all([command(cmd, cwd, env) for cmd, cwd in commands])
    cases = json.loads((CLIENT / "docs/evidence/2026-12-01-lecture/cases.json").read_text(encoding="utf-8"))
    for case in cases["cases"]:
        if "references" not in case:
            continue
        argv = [python,"-m","me3.files","--cache",cache,"search",source,"--",case["prompt"]]
        start = time.perf_counter()
        output = subprocess.run(argv, cwd=CLIENT, env=env, capture_output=True, check=True)
        result = json.loads(output.stdout)
        hits = result if isinstance(result,list) else result["hits"]
        found = {(hit["path"],hit.get("page")) for hit in hits}
        correct = all((ref["member"],ref["page"]) in found for ref in case["references"])
        print(json.dumps({"case":case["id"], "mode":"local retrieval", "expected_pages_found":correct,
                          "elapsed_ms":round(1000*(time.perf_counter()-start))}), flush=True)
        passed &= correct
    if args.live:
        question = "Why do the orange dots spread out in the CNN receptive field?"
        start = time.perf_counter()
        run = subprocess.run([node,install / "Launch-Beemo.mjs","--probe",question],
                             cwd=install, env=env, capture_output=True, timeout=180)
        events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith(b"{")]
        answers = [e["message"] for e in events if e.get("type") == "message_end"
                   and e.get("message",{}).get("role") == "assistant"]
        answer = "".join(b.get("text","") for b in answers[-1]["content"]) if answers else ""
        calls = [e["toolName"] for e in events if e.get("type") == "tool_execution_start"]
        correct = run.returncode == 0 and all(s in answer for s in ("cnn.pdf, p. 8","cnn-guide.pdf, p. 8"))
        print(json.dumps({"mode":"live typed Pi", "cited_expected_pages":correct, "tool_calls":calls,
                          "elapsed_ms":round(1000*(time.perf_counter()-start)), "answer":answer}))
        passed &= correct
    if args.browser:
        passed &= command([node,install / "Launch-Beemo.mjs","--browser-check"], INSTALL, env)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
