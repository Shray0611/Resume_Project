"""Rules for the reranker match, without a database."""

import unittest

from services.matching_engine import (
    DEFAULT_MIN_SIMILARITY,
    clamp_min_similarity,
    score_shortlist,
    shortlist_chunks,
    summarize_match,
)
from services.reranker import as_question, is_skill_section, normalize_tool_names
import services.matching_engine as matching_engine


def _section(distance, text, chunk_type="experience"):
    return {
        "distance": distance,
        "chunk_text": text,
        "chunk_type": chunk_type,
    }


class RuleTests(unittest.TestCase):
    def test_retrieval_reads_a_wide_set_before_reranking(self):
        self.assertGreaterEqual(matching_engine.TOP_K_CHUNKS, 24)
        self.assertLessEqual(matching_engine.RETRIEVAL_MIN_SIMILARITY, 0.35)
        self.assertFalse(hasattr(matching_engine, "EVIDENCE_TERMS"))
        self.assertFalse(hasattr(matching_engine, "TERM_FAMILIES"))

    def test_skill_lists_are_recognized_without_a_dictionary(self):
        self.assertTrue(is_skill_section("Technical Skills: AWS, GCP", None))
        self.assertTrue(is_skill_section("anything", "skills"))
        self.assertFalse(is_skill_section("Built Python services on AWS.", "experience"))
        self.assertEqual(
            as_question("Has familiarity with AWS and GCP."),
            "Does the candidate have familiarity with AWS and GCP?",
        )

    def test_default_bar_is_75_percent(self):
        self.assertEqual(DEFAULT_MIN_SIMILARITY, 0.75)
        self.assertEqual(clamp_min_similarity(None), 0.75)

    def test_bar_can_move_between_50_and_95(self):
        self.assertEqual(clamp_min_similarity(0.2), 0.5)
        self.assertEqual(clamp_min_similarity(0.6), 0.6)
        self.assertEqual(clamp_min_similarity(0.99), 0.95)

    def test_distant_sections_never_reach_the_reranker(self):
        rows = [
            _section(0.80, "too far"),
            _section(0.40, "close enough"),
        ]
        kept = shortlist_chunks(rows)
        self.assertEqual([row["chunk_text"] for row in kept], ["close enough"])

    def test_reranker_wins_over_a_higher_cosine(self):
        shortlist = [
            _section(0.20, "marketing campaigns and brand strategy", "summary"),
            _section(0.45, "Python services on AWS with Docker", "experience"),
        ]
        # Cosine would pick the first section (distance 0.20). The reranker does not.
        scored = score_shortlist(shortlist, [0.22, 0.91], min_similarity=0.75)
        self.assertEqual(scored["best_chunk_text"], "Python services on AWS with Docker")
        self.assertEqual(scored["similarity_score"], 0.91)
        self.assertTrue(scored["matched"])
        self.assertAlmostEqual(scored["raw_similarity"], 0.55)

    def test_high_cosine_cannot_rescue_a_weak_rerank(self):
        shortlist = [_section(0.10, "generic professional summary")]
        scored = score_shortlist(shortlist, [0.41], min_similarity=0.75)
        self.assertFalse(scored["matched"])
        self.assertEqual(scored["similarity_score"], 0.41)
        self.assertAlmostEqual(scored["raw_similarity"], 0.90)

    def test_empty_shortlist_scores_zero(self):
        scored = score_shortlist([], [], min_similarity=0.75)
        self.assertEqual(scored["similarity_score"], 0.0)
        self.assertFalse(scored["matched"])

    def test_score_count_must_match_sections(self):
        with self.assertRaises(ValueError):
            score_shortlist([_section(0.2, "Python")], [], min_similarity=0.75)

    def test_percentage_is_the_rerank_average(self):
        rows = [
            {"weight": 1, "similarity_score": 0.90, "matched": True},
            {"weight": 1, "similarity_score": 0.60, "matched": False},
        ]
        summary = summarize_match(rows, 0.75)
        self.assertEqual(summary["match_percentage"], 75.0)
        self.assertTrue(summary["passed"])
        self.assertEqual(summary["matched_requirements"], 1)

    def test_lowering_the_bar_changes_who_passes(self):
        rows = [
            {"weight": 1, "similarity_score": 0.68, "matched": False},
        ]
        strict = summarize_match(rows, 0.75)
        relaxed = summarize_match(rows, 0.60)
        self.assertFalse(strict["passed"])
        self.assertEqual(strict["match_percentage"], 68.0)
        self.assertTrue(relaxed["passed"])


class RerankerQualityTests(unittest.TestCase):
    """The real model must prefer a resume that actually fits the requirement."""

    @classmethod
    def setUpClass(cls):
        from services.reranker import get_reranker

        cls.reranker = get_reranker()

    def test_fitting_resume_beats_an_unrelated_one(self):
        requirement = (
            "Build and maintain backend services in Python, with AWS, Docker, and PostgreSQL."
        )
        fitting = (
            "Software engineer. Built Python FastAPI services, deployed them on AWS with Docker, "
            "and used PostgreSQL for the main database."
        )
        unrelated = (
            "Marketing manager. Planned brand campaigns, wrote social copy, and coordinated "
            "influencer partnerships for a consumer skincare line."
        )
        adjacent = (
            "Backend engineer. Built Java Spring Boot services, deployed them on Azure with "
            "Kubernetes, and used SQL Server."
        )
        fitting_score, unrelated_score, adjacent_score = self.reranker.score(
            requirement,
            [fitting, unrelated, adjacent],
        )
        print(
            f"\nrerank probabilities fitting={fitting_score:.3f} "
            f"unrelated={unrelated_score:.3f} adjacent={adjacent_score:.3f}"
        )
        self.assertGreater(fitting_score, unrelated_score + 0.15)
        self.assertGreater(fitting_score, adjacent_score)
        self.assertGreaterEqual(fitting_score, 0.75)
        self.assertLess(unrelated_score, 0.75)

    def test_skill_list_clears_the_bar_when_the_tools_are_present(self):
        requirement = (
            "Has familiarity with data pipelines, APIs, and cloud infrastructure such as AWS and GCP."
        )
        sections = [
            {
                "chunk_type": "skills",
                "chunk_text": "Technical Skills: Streamlit, Excel, Minitab, AWS, Azure, GCP",
            },
            {
                "chunk_type": "skills",
                "chunk_text": "Technical Skills: Excel, PowerPoint, Word",
            },
            {
                "chunk_type": "summary",
                "chunk_text": (
                    "Marketing manager. Planned brand campaigns and influencer partnerships."
                ),
            },
        ]
        aws_score, office_score, marketing_score = self.reranker.score_sections(
            requirement,
            sections,
        )
        print(
            f"\nskill-list probabilities aws={aws_score:.3f} "
            f"office={office_score:.3f} marketing={marketing_score:.3f}"
        )
        self.assertGreaterEqual(aws_score, 0.75)
        self.assertLess(office_score, 0.5)
        self.assertLess(marketing_score, 0.5)

    def test_react_alias_and_different_tools(self):
        react_bullet = {
            "chunk_type": "experience",
            "chunk_text": "Experience as Frontend Engineer: Built the customer dashboard in React.js and Next.js.",
        }
        react_skills = {
            "chunk_type": "skills",
            "chunk_text": "Technical Skills: React.js, Next.js, HTML, CSS",
        }
        vue_bullet = {
            "chunk_type": "experience",
            "chunk_text": "Experience as Frontend Engineer: Built the customer dashboard in Vue and Nuxt.",
        }
        mysql_bullet = {
            "chunk_type": "experience",
            "chunk_text": "Experience as Backend Engineer: Used MySQL for the billing database.",
        }
        react_from_bullet, vue_score = self.reranker.score_sections(
            "Has strong proficiency in React.",
            [react_bullet, vue_bullet],
        )
        react_from_skills = self.reranker.score_sections(
            "Has strong proficiency in React.",
            [react_skills],
        )[0]
        node_score = self.reranker.score_sections(
            "Has strong proficiency in Node.js.",
            [{
                "chunk_type": "skills",
                "chunk_text": "Technical Skills: Node, Express, PostgreSQL",
            }],
        )[0]
        mysql_score = self.reranker.score_sections(
            "Has experience with PostgreSQL.",
            [mysql_bullet],
        )[0]
        print(
            f"\naliases react_bullet={react_from_bullet:.3f} react_skills={react_from_skills:.3f} "
            f"node={node_score:.3f} vue={vue_score:.3f} mysql={mysql_score:.3f}"
        )
        self.assertGreaterEqual(react_from_bullet, 0.75)
        self.assertGreaterEqual(react_from_skills, 0.75)
        self.assertGreaterEqual(node_score, 0.75)
        self.assertLess(vue_score, 0.5)
        self.assertLess(mysql_score, 0.5)

    def test_postgres_is_normalized_to_postgresql(self):
        self.assertEqual(normalize_tool_names("Postgres and postgres"), "PostgreSQL and PostgreSQL")
        self.assertEqual(normalize_tool_names("PostgreSQL"), "PostgreSQL")
        self.assertEqual(normalize_tool_names("React.js and ReactJS"), "React and React")
        self.assertEqual(normalize_tool_names("k8s"), "Kubernetes")

        data_models = "Has designed and implemented secure, auditable data models in Postgres."
        postgres_skills = self.reranker.score_sections(
            data_models,
            [{
                "chunk_type": "skills",
                "chunk_text": "Technical Skills: PostgreSQL",
            }],
        )[0]
        postgres_bullet = self.reranker.score_sections(
            "Has strong proficiency in PostgreSQL.",
            [{
                "chunk_type": "experience",
                "chunk_text": "Experience as Backend Engineer: Designed the billing schema in Postgres.",
            }],
        )[0]
        long_list = self.reranker.score_sections(
            data_models,
            [{
                "chunk_type": "skills",
                "chunk_text": (
                    "Technical Skills: Python, Go, Java, JavaScript, TypeScript, SQL, "
                    "FastAPI, Flask, React.js, Node.js, Express, Spring Boot, Next.js, "
                    "PostgreSQL, MongoDB, Redis, MySQL, Docker, Kubernetes"
                ),
            }],
        )[0]
        mysql_skills = self.reranker.score_sections(
            data_models,
            [{
                "chunk_type": "skills",
                "chunk_text": "Technical Skills: MySQL, Redis, MongoDB",
            }],
        )[0]
        print(
            f"\npostgres skills={postgres_skills:.3f} long={long_list:.3f} "
            f"bullet={postgres_bullet:.3f} mysql={mysql_skills:.3f}"
        )
        self.assertGreaterEqual(postgres_skills, 0.75)
        self.assertGreaterEqual(long_list, 0.75)
        self.assertGreaterEqual(postgres_bullet, 0.75)
        self.assertLess(mysql_skills, 0.5)


if __name__ == "__main__":
    unittest.main()
