"""The 1-to-5 match math, without calling Groq."""

import unittest

from services.llm_match import apply_judgement, green_flag_texts, pack_evidence, plain_requirement


def _chunk(chunk_id, text, distance=0.2, chunk_type="experience"):
    return {
        "id": chunk_id,
        "chunk_text": text,
        "chunk_type": chunk_type,
        "distance": distance,
    }


class ScoreMathTests(unittest.TestCase):
    def test_leading_has_is_removed(self):
        self.assertEqual(
            plain_requirement("Has experience building systems in production."),
            "Experience building systems in production.",
        )

    def test_green_flags_come_from_the_job(self):
        self.assertEqual(green_flag_texts({"green": ["Startup", " "], "red": ["No"]}), ["Startup"])
        self.assertEqual(green_flag_texts(None), [])

    def test_packet_keeps_every_requirements_closest_section_first(self):
        first = [_chunk("a", "python", 0.1), _chunk("b", "aws", 0.2)]
        second = [_chunk("a", "python", 0.15), _chunk("c", "agents", 0.3)]
        packed = pack_evidence([first, second], per_limit=2, total_limit=3)
        self.assertEqual([row["id"] for row in packed], ["a", "b", "c"])

    def test_no_green_flags_keeps_the_requirements_average(self):
        requirements = [
            {"requirement_id": "req-1", "text": "Python", "weight": 1, "evidence": []},
            {"requirement_id": "req-2", "text": "AWS", "weight": 1, "evidence": []},
        ]
        packet = [_chunk("chunk-1", "Built Python services on AWS.")]
        model = {
            "requirement_matches": [
                {"requirement_id": "R1", "score": 5, "matched_resume_chunks": [{"chunk_id": "C1"}], "explanation": "Python is stated."},
                {"requirement_id": "R2", "score": 3, "matched_resume_chunks": [{"chunk_id": "C1"}], "explanation": "AWS is only part of it."},
            ],
            "green_flag_matches": [],
            "summary": {"requirements_average": 9, "final_score": 9},
        }
        judged = apply_judgement(requirements, [], packet, model, 0.75)
        self.assertEqual([row["llm_score"] for row in judged["matches"]], [5, 3])
        self.assertEqual(judged["requirements_average"], 4.0)
        self.assertIsNone(judged["green_flags_average"])
        self.assertEqual(judged["final_score"], 4.0)
        self.assertEqual(judged["match_percentage"], 80.0)
        self.assertTrue(judged["matches"][0]["matched"])
        self.assertFalse(judged["matches"][1]["matched"])
        self.assertEqual(judged["matches"][0]["cited_chunks"][0]["text"], "Built Python services on AWS.")

    def test_green_flags_are_averaged_with_the_requirements(self):
        requirements = [
            {"requirement_id": "req-1", "text": "Python", "weight": 1, "evidence": []},
        ]
        packet = [_chunk("chunk-1", "Built Python services.")]
        model = {
            "requirement_matches": [
                {"requirement_id": "R1", "score": 4, "matched_resume_chunks": [{"chunk_id": "C1"}]},
            ],
            "green_flag_matches": [
                {"green_flag_id": "G1", "score": 2, "matched_resume_chunks": [{"chunk_id": "C1"}]},
            ],
        }
        judged = apply_judgement(requirements, ["Startup experience"], packet, model, 0.75)
        self.assertEqual(judged["requirements_average"], 4.0)
        self.assertEqual(judged["green_flags_average"], 2.0)
        self.assertEqual(judged["final_score"], 3.0)
        self.assertEqual(judged["match_percentage"], 60.0)
        self.assertFalse(judged["passed"])

    def test_a_score_without_a_real_chunk_falls_to_one(self):
        requirements = [
            {"requirement_id": "req-1", "text": "Python", "weight": 1, "evidence": []},
        ]
        packet = [_chunk("chunk-1", "Built Python services.")]
        model = {
            "requirement_matches": [
                {
                    "requirement_id": "R1",
                    "score": 5,
                    "matched_resume_chunks": [{"chunk_id": "made-up", "text": "Invented quote"}],
                }
            ]
        }
        judged = apply_judgement(requirements, [], packet, model, 0.75)
        self.assertEqual(judged["matches"][0]["llm_score"], 1)
        self.assertEqual(judged["matches"][0]["cited_chunks"], [])
        self.assertEqual(judged["final_score"], 1.0)

    def test_a_missing_requirement_scores_one(self):
        requirements = [
            {"requirement_id": "req-1", "text": "Python", "weight": 1, "evidence": []},
            {"requirement_id": "req-2", "text": "Kubernetes", "weight": 1, "evidence": []},
        ]
        judged = apply_judgement(requirements, [], [], {}, 0.75)
        self.assertEqual([row["llm_score"] for row in judged["matches"]], [1, 1])
        self.assertEqual(judged["final_score"], 1.0)
        self.assertEqual(judged["match_percentage"], 20.0)


if __name__ == "__main__":
    unittest.main()
