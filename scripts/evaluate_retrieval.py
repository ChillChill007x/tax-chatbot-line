"""Offline evaluation of curated retrieval cases; no network or live user data."""
import json
import time
from pathlib import Path
from app.retrieval import answer, corpus


def main():
    cases = json.loads(Path("tests/retrieval_cases.json").read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        start = time.perf_counter()
        result = answer(case["question"], case.get("context"))
        elapsed = (time.perf_counter() - start) * 1000
        passed = result["confident"] == case["confident"]
        passed &= case.get("contains", "") in result["answer"]
        passed &= "reason" not in case or case["reason"] == result["reason"]
        passed &= "source_count" not in case or case["source_count"] == len(result["sources"])
        rows.append({"question":case["question"], "passed":passed, "reason":result["reason"], "latency_ms":round(elapsed,2)})
        print(f"{'PASS' if passed else 'FAIL'} {case['question']}")
    report = {"mode":"local_extractive", "tax_year":"2568", "chunks":len(corpus()), "passed":sum(row["passed"] for row in rows),
              "total":len(rows), "mean_local_latency_ms":round(sum(row["latency_ms"] for row in rows)/len(rows),2),
              "note":"Curated regression cases only; excludes LINE API and hosting latency. Not a real-world accuracy estimate.", "cases":rows}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/retrieval-evaluation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{report['passed']}/{report['total']} passed; mean local retrieval {report['mean_local_latency_ms']} ms")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
