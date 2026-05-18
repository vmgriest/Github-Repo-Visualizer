from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class EvalResult:
    repo: str
    rouge_l: float
    factual_score: float
    latency_ms: int | None


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate generated repository summaries.")
    parser.add_argument("--cases", default="evaluation/cases.json", help="Path to evaluation cases JSON")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    results = [evaluate_case(case) for case in cases]
    if args.json:
        print(json.dumps([result.__dict__ for result in results], indent=2))
        return

    print("repo,rouge_l,factual_score,latency_ms")
    for result in results:
        latency = "" if result.latency_ms is None else str(result.latency_ms)
        print(f"{result.repo},{result.rouge_l:.3f},{result.factual_score:.3f},{latency}")
    if results:
        print(
            "average,"
            f"{sum(result.rouge_l for result in results) / len(results):.3f},"
            f"{sum(result.factual_score for result in results) / len(results):.3f},"
        )


def evaluate_case(case: dict) -> EvalResult:
    generated = case["generated_summary"]
    ideal = case["ideal_summary"]
    facts = case.get("required_facts", [])
    return EvalResult(
        repo=case["repo"],
        rouge_l=rouge_l_f1(generated, ideal),
        factual_score=factual_score(generated, facts),
        latency_ms=case.get("latency_ms"),
    )


def rouge_l_f1(generated: str, ideal: str) -> float:
    generated_tokens = _tokens(generated)
    ideal_tokens = _tokens(ideal)
    if not generated_tokens or not ideal_tokens:
        return 0.0
    lcs = _lcs_length(generated_tokens, ideal_tokens)
    precision = lcs / len(generated_tokens)
    recall = lcs / len(ideal_tokens)
    return 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)


def factual_score(generated: str, required_facts: list[str]) -> float:
    if not required_facts:
        return 1.0
    lowered = generated.lower()
    hits = sum(1 for fact in required_facts if fact.lower() in lowered)
    return hits / len(required_facts)


def _tokens(text: str) -> list[str]:
    return [token.strip(".,:;!?()[]{}\"'").lower() for token in text.split() if token.strip()]


def _lcs_length(left: list[str], right: list[str]) -> int:
    previous = [0] * (len(right) + 1)
    for left_token in left:
        current = [0]
        for index, right_token in enumerate(right, start=1):
            if left_token == right_token:
                current.append(previous[index - 1] + 1)
            else:
                current.append(max(previous[index], current[-1]))
        previous = current
    return previous[-1]


if __name__ == "__main__":
    main()
