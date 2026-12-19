"""Local checks for the sample ontology and retrieval behavior; no API calls."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import example


class OntologyRAGTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parent
        cls.ontology = json.loads((directory / "ontology.json").read_text(encoding="utf-8"))
        cls.documents = json.loads((directory / "documents.json").read_text(encoding="utf-8"))

    def test_aliases_are_case_insensitive_and_use_word_boundaries(self):
        self.assertEqual(
            example.match_concepts("What checks precede RESETTING 2FA?", self.ontology),
            {"mfa_reset"},
        )
        self.assertEqual(example.match_concepts("MFA resetter", self.ontology), set())

    def test_subtype_inherits_parent_requirements_without_visiting_siblings(self):
        self.assertEqual(
            example.expand_concepts({"mfa_reset"}, self.ontology),
            {"mfa_reset", "account_recovery", "identity_verification"},
        )

    def test_cycles_terminate(self):
        ontology = {
            "child": {"is_a": ["parent"]},
            "parent": {"requires": ["child"]},
        }
        self.assertEqual(example.expand_concepts({"child"}, ontology), {"child", "parent"})

    def test_default_question_retrieves_direct_and_inherited_evidence(self):
        matched = example.match_concepts("What checks are needed before resetting 2FA?", self.ontology)
        expanded = example.expand_concepts(matched, self.ontology)
        ranked = example.retrieve_documents(self.documents, matched, expanded)
        self.assertEqual(
            [(document["id"], score) for document, score in ranked],
            [("mfa-procedure", 3), ("identity-checklist", 1), ("recovery-policy", 1)],
        )
        self.assertEqual(
            example.retrieve_documents(self.documents, matched, expanded, top_k=1)[0][0]["id"],
            "mfa-procedure",
        )

    def test_unrelated_question_has_no_results(self):
        matched = example.match_concepts("What is the weather?", self.ontology)
        self.assertEqual(matched, set())
        self.assertEqual(example.retrieve_documents(self.documents, matched, set()), [])

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            example.retrieve_documents(self.documents, set(), set(), top_k=0)

    def test_sample_references_and_source_ids_are_valid(self):
        for concept in self.ontology.values():
            for target in concept.get("is_a", []) + concept.get("requires", []):
                self.assertIn(target, self.ontology)
        ids = [document["id"] for document in self.documents]
        self.assertEqual(len(ids), len(set(ids)))
        for document in self.documents:
            self.assertTrue(document["text"].strip())
            for tag in document["concepts"]:
                self.assertIn(tag, self.ontology)

    def test_generation_receives_retrieved_sources_only(self):
        with patch.object(example, "OpenAI") as openai, redirect_stdout(io.StringIO()) as output:
            client = openai.return_value.__enter__.return_value
            client.responses.create.return_value.output_text = "Verify identity [identity-checklist]."
            example.main()
        request = client.responses.create.call_args.kwargs
        self.assertIn("[mfa-procedure]", request["input"])
        self.assertIn("[identity-checklist]", request["input"])
        self.assertIn("[recovery-policy]", request["input"])
        self.assertNotIn("[password-procedure]", request["input"])
        self.assertNotIn("[billing-policy]", request["input"])
        self.assertIn("Verify identity [identity-checklist].", output.getvalue())


if __name__ == "__main__":
    unittest.main()
