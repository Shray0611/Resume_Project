"""Chunk RRF grouped by resume → candidate rankings (no DB)."""

import unittest

from services.hybrid_retrieval import aggregate_candidate_rrf, fuse_id_rankings


class ChunkCandidateRankingTests(unittest.TestCase):
    def test_groups_chunks_by_resume_and_ranks_candidates(self):
        chunk_index = {
            "c1": {
                "id": "c1",
                "resume_id": "rA",
                "chunk_type": "experience",
                "chunk_text": "Python AWS backend",
            },
            "c2": {
                "id": "c2",
                "resume_id": "rB",
                "chunk_type": "experience",
                "chunk_text": "Python FastAPI PostgreSQL",
            },
            "c3": {
                "id": "c3",
                "resume_id": "rB",
                "chunk_type": "skills",
                "chunk_text": "AWS Docker Kubernetes",
            },
            "c4": {
                "id": "c4",
                "resume_id": "rA",
                "chunk_type": "summary",
                "chunk_text": "Marketing campaigns",
            },
        }
        req1_vector = ["c1", "c4", "c2"]
        req1_bm25 = ["c2", "c1", "c3"]
        req2_vector = ["c3", "c2", "c1"]
        req2_bm25 = ["c2", "c3", "c4"]

        req1_rrf = fuse_id_rankings(req1_vector, req1_bm25)
        req2_rrf = fuse_id_rankings(req2_vector, req2_bm25)
        labels = [
            {"requirement_id": "R1", "requirement_text": "Python backend"},
            {"requirement_id": "R2", "requirement_text": "AWS cloud"},
        ]
        rolled = aggregate_candidate_rrf([req1_rrf, req2_rrf], chunk_index, labels)

        self.assertIn("rA", rolled)
        self.assertIn("rB", rolled)
        self.assertEqual(rolled["rA"]["req_hits"], 2)
        self.assertEqual(rolled["rB"]["req_hits"], 2)
        self.assertGreater(rolled["rB"]["rrf_score"], rolled["rA"]["rrf_score"])

        order = sorted(
            rolled.keys(),
            key=lambda rid: (-rolled[rid]["rrf_score"], rid),
        )
        print(f"\ncandidate order: {order}")
        print(f"rB rrf={rolled['rB']['rrf_score']} evidence={len(rolled['rB']['evidence'])}")
        print(f"rA rrf={rolled['rA']['rrf_score']} evidence={len(rolled['rA']['evidence'])}")
        self.assertEqual(order[0], "rB")
        self.assertTrue(all(row.get("chunk_excerpt") for row in rolled["rB"]["evidence"]))


if __name__ == "__main__":
    unittest.main()