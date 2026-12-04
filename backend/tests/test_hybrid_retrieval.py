"""BM25 + RRF unit tests (no database)."""

import unittest

from services.hybrid_retrieval import (
    BM25,
    bm25_scores_for_ids,
    fuse_vector_and_bm25,
    reciprocal_rank_fusion,
    ranks_from_scores,
)


class HybridRetrievalTests(unittest.TestCase):
    def test_bm25_prefers_keyword_overlap(self):
        corpus = [
            "Python FastAPI AWS PostgreSQL backend engineer",
            "Brand marketing social media influencer campaigns",
        ]
        bm25 = BM25(corpus)
        scores = bm25.score_all("Python AWS backend services")
        self.assertGreater(scores[0], scores[1])

    def test_rrf_blends_two_rankings(self):
        fused = reciprocal_rank_fusion(
            [
                ["a", "b", "c"],
                ["b", "a", "c"],
            ],
            k=60,
        )
        self.assertGreater(fused["b"], fused["c"])
        self.assertGreater(fused["a"], fused["c"])

    def test_fusion_can_promote_bm25_winner(self):
        vector = {"r3": 95.0, "r1": 90.0, "r2": 85.0}
        bm25 = {"r2": 20.0, "r1": 2.0, "r3": 0.5}
        rrf, v_rank, b_rank = fuse_vector_and_bm25(vector, bm25)
        self.assertEqual(v_rank["r3"], 1)
        self.assertEqual(b_rank["r2"], 1)
        vector_only = ranks_from_scores(vector)
        order = sorted(
            rrf.keys(),
            key=lambda key: (-rrf[key], -bm25[key]),
        )
        print(f"\nvector-only: {vector_only}")
        print(f"RRF order: {order}")
        print(f"RRF scores: {rrf}")
        self.assertEqual(vector_only[0], "r3")
        self.assertEqual(order[0], "r2")

    def test_bm25_scores_for_ids(self):
        docs = {
            "x": "kubernetes docker terraform",
            "y": "excel powerpoint word",
        }
        scores = bm25_scores_for_ids("kubernetes docker", docs)
        self.assertGreater(scores["x"], scores["y"])


if __name__ == "__main__":
    unittest.main()