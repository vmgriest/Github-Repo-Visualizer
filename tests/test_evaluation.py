from evaluation.run_eval import factual_score, rouge_l_f1


def test_rouge_l_f1_scores_overlap():
    score = rouge_l_f1("FastAPI app with Redis cache", "FastAPI service with Redis caching")

    assert 0 < score < 1


def test_factual_score_counts_required_terms():
    score = factual_score("FastAPI service using Redis", ["FastAPI", "Redis", "Mermaid"])

    assert score == 2 / 3
