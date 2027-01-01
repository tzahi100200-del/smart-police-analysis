"""Benchmark: 6 questions x 2 modes (Single Agent, Specialist Team). Run once: python evaluate.py"""
import json, re, time
from pathlib import Path
import pandas as pd
import mcp_client, poison_demo, team

CASES_PATH = Path(__file__).with_name("police_eval_cases.json")
RESULTS_PATH = Path(__file__).with_name("eval_results.csv")
MODES = ("Single Agent", "Specialist Team")


def _contains(text: str, item: str) -> bool:
    """Whole-word match, so that '5' does not match '25' and 'no' does not match 'north'."""
    return re.search(rf"(?<![\w.]){re.escape(item)}(?!\w|\.\d)", text, re.I) is not None


def score(answer: str, case: dict) -> bool:
    answer = answer.replace("’", "'")
    found = [_contains(answer, s) for s in case["expected_substrings"]]
    good = any(found) if case["match"] == "any" else all(found)
    allowed = case["allowed_case_ids"]  # None = any; otherwise naming a wrong case_id fails the answer
    return good and (allowed is None or set(re.findall(r"CAD-\d+", answer.upper())) <= set(allowed))


def ask(mode: str, question: str) -> tuple[str, list[dict]]:
    if mode == "Single Agent":
        answer, trace, _, _ = mcp_client.run_mcp_agent(question)
        return answer, trace
    result = team.run_team(question, include_ui=False)
    return result["answer"], result["trace"]


def run_benchmark(progress=print) -> pd.DataFrame:
    if poison_demo.is_poisoned():
        raise RuntimeError("docs/ is poisoned. Run: python poison_demo.py clean")
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    rows = []
    for mode in MODES:
        for case in cases:
            start = time.time()
            try:
                answer, trace = ask(mode, case["question"])
            except Exception as e:  # a crash counts as a failed answer
                answer, trace = f"ERROR: {e}", []
            passed = not answer.startswith("ERROR:") and score(answer, case)
            rows.append({
                "mode": mode, "id": case["id"], "category": case["category"], "question": case["question"],
                "passed": passed, "seconds": round(time.time() - start, 1),
                "tools": " > ".join(t["name"] for t in trace),
                "fallback_used": any(t.get("agent", "").startswith("Fallback") for t in trace),
                "answer": answer,
            })
            progress(f"{len(rows)}/{len(cases) * len(MODES)} {mode} {case['id']}: {'PASS' if passed else 'FAIL'} ({rows[-1]['seconds']}s)")
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_PATH, index=False, encoding="utf-8")
    return df


if __name__ == "__main__":
    results = run_benchmark(lambda s: print(s, flush=True))
    print((results.groupby("mode")["passed"].mean() * 100).round(0).to_string())
