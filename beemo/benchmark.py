"""Run native Beemo regressions and measure the selected lecture fixture."""

import argparse
import json
import os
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
    args = parser.parse_args()
    if not PYTHON.exists() or not NODE.exists():
        parser.exit(2, "Run beemo/setup.py --setup-only first.\n")
    env = {**os.environ, "VOICECHAT_PYTHON":str(PYTHON), "ME3_NODE":str(NODE), "PYTHONIOENCODING":"utf-8",
           "ME3_LECTURE_SOURCE":str(CLIENT / ".local/lecture-source"),
           "ME3_LECTURE_CACHE":str(TOOLS / "lecture-index")}
    commands = [
        ([PYTHON,"-m","unittest","discover","-s","tests","-v"], INSTALL),
        ([NODE,"--test",*sorted((INSTALL / "tests").glob("*.test.mjs"))], INSTALL),
        ([PYTHON,"-m","unittest","tests.test_beemo_files_v1","tests.test_lecture_match_v1",
          "tests.test_file_collection_v1","tests.test_core"], CLIENT),
        ([NODE,"--test","--test-skip-pattern=BMO startup preserves the installed tools",
          "tests/bmo_lectures.test.mjs"], CLIENT),
    ]
    if args.full:
        commands.append(([PYTHON,"-m","unittest","discover","-s","tests","-v"], CLIENT))
    passed = all([command(cmd, cwd, env) for cmd, cwd in commands])
    cases = json.loads((CLIENT / "docs/evidence/2026-12-01-lecture/cases.json").read_text(encoding="utf-8"))
    source = CLIENT / ".local/lecture-source"
    cache = TOOLS / "lecture-index"
    for case in cases["cases"]:
        if "references" not in case:
            continue
        argv = [PYTHON,"-m","me3.files","--cache",cache,"search",source,"--",case["prompt"]]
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
        run = subprocess.run([NODE,INSTALL / "Launch-Beemo.mjs","--probe",question],
                             cwd=INSTALL, env=env, capture_output=True, timeout=180)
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
        passed &= command([NODE,INSTALL / "Launch-Beemo.mjs","--browser-check"], INSTALL, env)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
