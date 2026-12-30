"""Run a focused Compass retrieval regression without a model or network."""
import json
import os
from pathlib import Path
from .retrieval import ask_compass, load_index


def evaluate():
    cases = json.loads((Path(__file__).parent / "atlas-compass/evaluation.json").read_text())
    previous = os.environ.get("QV_COMPASS_MODEL")
    os.environ["QV_COMPASS_MODEL"] = ""
    results = []
    try:
        meta, documents, digest = load_index()
        for case in cases:
            result = ask_compass(case["query"], case.get("previous_query"))
            if "mode" in case:
                passed = result["mode"] == case["mode"]
            else:
                passed = (result["mode"] == "extract" and bool(result["sources"])
                          and result["sources"][0]["path"] == case["path"]
                          and case["contains"].casefold() in result["answer"].casefold())
            results.append({"id": case["id"], "pass": passed, "mode": result["mode"],
                            "metrics": result["metrics"]})
    finally:
        if previous is None:
            os.environ.pop("QV_COMPASS_MODEL", None)
        else:
            os.environ["QV_COMPASS_MODEL"] = previous
    return {"scope": "targeted regression, not a general accuracy or token benchmark",
            "snapshot_sha256": digest, "publication_revision": meta[0]["provenance"]["revision"],
            "collection_chars": sum(map(len, documents.values())),
            "passed": sum(r["pass"] for r in results), "total": len(results), "cases": results}


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["passed"] == report["total"] else 1)
