"""Local RDF, inference, SHACL, SPARQL, and mocked generation checks."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from unittest.mock import patch

from owlrl import DeductiveClosure, RDFS_OWLRL_Semantics
from rdflib import Graph, Literal, RDF, RDFS, XSD

import example

EX = example.EX


def copy_graph(graph):
    return Graph() + graph


class OntologyRAGTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.ontology, cls.shapes = example.load_graphs()
        cls.graph = example.build_knowledge_graph()

    def test_four_core_relationships_have_expected_domains_and_ranges(self):
        for predicate, source, target in (
            (EX.belongsTo, EX.Product, EX.Category),
            (EX.suppliedBy, EX.Product, EX.Supplier),
            (EX.isInventoryOf, EX.Inventory, EX.Product),
            (EX.storedIn, EX.Inventory, EX.StorageArea),
        ):
            with self.subTest(predicate=predicate):
                self.assertIn((predicate, RDFS.domain, source), self.ontology)
                self.assertIn((predicate, RDFS.range, target), self.ontology)

    def test_sample_conforms_without_owl_inference(self):
        example.validate_inventory(self.data, self.ontology, self.shapes)

    def test_rdfs_and_owl_classification_are_inferred_not_preasserted(self):
        for product in (EX.GreekYogurt, EX.WholeMilk):
            with self.subTest(product=product):
                self.assertNotIn((product, RDF.type, EX.Product), self.data)
                self.assertNotIn((product, RDF.type, EX.RefrigeratedProduct), self.data)
                self.assertIn((product, RDF.type, EX.Product), self.graph)
                self.assertIn((product, RDF.type, EX.RefrigeratedProduct), self.graph)
        self.assertNotIn((EX.Chickpeas, RDF.type, EX.RefrigeratedProduct), self.graph)

    def test_owl_classification_responds_to_the_refrigeration_fact(self):
        graph = self.ontology + self.data
        graph.set((EX.Chickpeas, EX.requiresRefrigeration, Literal(True)))
        DeductiveClosure(RDFS_OWLRL_Semantics, rdfs_closure=True).expand(graph)
        self.assertIn((EX.Chickpeas, RDF.type, EX.RefrigeratedProduct), graph)

    def test_shacl_rejects_missing_multiple_negative_and_inconsistent_fields(self):
        cases = (
            (EX.storedIn, []),
            (EX.storedIn, [EX.DairyDisplayCase, EX.BackroomWalkInCooler]),
            (EX.quantity, []),
            (EX.quantity, [Literal(-1)]),
            (EX.quantity, [Literal("14")]),
            (EX.reserved, [Literal(-1)]),
            (EX.onHold, [Literal(-1)]),
            (EX.reserved, [Literal(12)]),  # 12 reserved + 3 held exceeds 14.
            (EX.expiresAt, [Literal("2026-12-21")]),
            (EX.expiresAt, [Literal("2026-12-21T00:00:00", datatype=XSD.dateTime)]),
            (EX.isInventoryOf, [EX.UndefinedProduct]),
        )
        for predicate, values in cases:
            with self.subTest(predicate=predicate, values=values):
                data = copy_graph(self.data)
                data.remove((EX.GreekYogurtDisplayStock, predicate, None))
                for value in values:
                    data.add((EX.GreekYogurtDisplayStock, predicate, value))
                with self.assertRaisesRegex(ValueError, "SHACL validation failed"):
                    example.validate_inventory(data, self.ontology, self.shapes)

    def test_shacl_rejects_wrong_relationship_target_type(self):
        data = copy_graph(self.data)
        data.set((EX.GreekYogurt, EX.belongsTo, EX.MeadowbrookCreamery))
        with self.assertRaisesRegex(ValueError, "SHACL validation failed"):
            example.validate_inventory(data, self.ontology, self.shapes)

    def test_shacl_requires_product_type_before_domain_inference(self):
        data = copy_graph(self.data)
        data.remove((EX.GreekYogurt, RDF.type, None))
        with self.assertRaisesRegex(ValueError, "SHACL validation failed"):
            example.validate_inventory(data, self.ontology, self.shapes)

    def test_invalid_data_stops_before_reasoning_and_generation(self):
        data = copy_graph(self.data)
        data.remove((EX.GreekYogurtDisplayStock, EX.storedIn, None))
        with (
            patch.object(example, "load_graphs", return_value=(data, self.ontology, self.shapes)),
            patch.object(example, "DeductiveClosure") as reasoning,
            patch.object(example, "OpenAI") as openai,
            redirect_stderr(io.StringIO()) as errors,
            self.assertRaises(SystemExit) as stopped,
        ):
            example.main(["--generate"])
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn("SHACL validation failed", errors.getvalue())
        reasoning.assert_not_called()
        openai.assert_not_called()

    def test_labels_aliases_skus_and_ids_are_resolved_within_entity_type(self):
        for name in ("GREEK YOGHURT", "WFM-DEMO-YOG-001", "GreekYogurt"):
            with self.subTest(name=name):
                self.assertEqual(example.resolve_entity(self.graph, name, EX.Product), EX.GreekYogurt)
        for name in ("Greek yogurty", "unknown product", "Meadowbrook"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                example.resolve_entity(self.graph, name, EX.Product)

    def test_product_query_joins_both_positions_without_shared_products(self):
        rows = example.query_inventory(self.graph, product="Greek yogurt")
        self.assertEqual(
            {row["inventory"] for row in rows},
            {EX.GreekYogurtDisplayStock, EX.GreekYogurtBackroomStock},
        )
        self.assertEqual(sum(int(row["available"]) for row in rows), 10)
        for row in rows:
            self.assertEqual(str(row["categoryLabel"]), "Refrigerated dairy")
            self.assertEqual(str(row["supplierLabel"]), "Meadowbrook Creamery")
            self.assertTrue(row["refrigerated"].toPython())

    def test_supplier_category_and_storage_area_filters(self):
        expected_dairy = {
            EX.GreekYogurtDisplayStock, EX.GreekYogurtBackroomStock, EX.WholeMilkDisplayStock,
        }
        for filters in ({"supplier": "Meadowbrook"}, {"category": "dairy products"}):
            with self.subTest(filters=filters):
                rows = example.query_inventory(self.graph, **filters)
                self.assertEqual({row["inventory"] for row in rows}, expected_dairy)
        for name in ("backroom cooler", "Backroom walk-in cooler", "BackroomWalkInCooler"):
            with self.subTest(storage_area=name):
                rows = example.query_inventory(self.graph, storage_area=name)
                self.assertEqual([row["inventory"] for row in rows], [EX.GreekYogurtBackroomStock])
                self.assertEqual(str(rows[0]["storageAreaLabel"]), "Backroom walk-in cooler")

    def test_multiple_filters_are_conjunctive(self):
        rows = example.query_inventory(
            self.graph, product="Greek yogurt", storage_area="front dairy case",
        )
        self.assertEqual([row["inventory"] for row in rows], [EX.GreekYogurtDisplayStock])
        self.assertEqual(int(rows[0]["available"]), 6)
        self.assertEqual(example.query_inventory(self.graph, product="Greek yogurt", supplier="Harvest Pantry"), [])

    def test_refrigerated_filter_queries_inferred_class(self):
        rows = example.query_inventory(self.graph, refrigerated_only=True)
        self.assertEqual({row["inventory"] for row in rows}, {
            EX.GreekYogurtDisplayStock, EX.GreekYogurtBackroomStock, EX.WholeMilkDisplayStock,
        })

    def test_expiry_window_includes_cutoff_and_excludes_later_inventory(self):
        rows = example.query_inventory(self.graph, as_of=date(2026, 12, 20), days=3)
        self.assertEqual({row["inventory"] for row in rows}, {
            EX.GreekYogurtDisplayStock, EX.GreekYogurtBackroomStock, EX.WholeMilkDisplayStock,
        })

    def test_expiry_window_lower_and_upper_boundaries_and_already_expired_inventory(self):
        graph = copy_graph(self.graph)
        for inventory, expiry in (
            (EX.GreekYogurtDisplayStock, "2026-12-19T23:59:59Z"),
            (EX.GreekYogurtBackroomStock, "2026-12-20T00:00:00Z"),
            (EX.WholeMilkDisplayStock, "2026-12-23T00:00:00Z"),
            (EX.ChickpeaShelfStock, "2026-12-23T00:00:01Z"),
        ):
            graph.set((inventory, EX.expiresAt, Literal(expiry, datatype=XSD.dateTime)))
        rows = example.query_inventory(graph, as_of=date(2026, 12, 20), days=3)
        self.assertEqual(
            {row["inventory"] for row in rows},
            {EX.GreekYogurtBackroomStock, EX.WholeMilkDisplayStock},
        )
        rows = example.query_inventory(graph, as_of=date(2026, 12, 20), days=0)
        self.assertEqual([row["inventory"] for row in rows], [EX.GreekYogurtBackroomStock])

    def test_negative_or_overflowing_expiry_window_is_rejected(self):
        for days in (-1, 10**12):
            with self.subTest(days=days), self.assertRaises(ValueError):
                example.query_inventory(self.graph, as_of=date(2026, 12, 20), days=days)

    def test_evidence_totals_keep_products_units_and_selected_scope_separate(self):
        evidence = example.format_evidence(example.query_inventory(self.graph))
        self.assertIn("[total-GreekYogurt] organic Greek yogurt: 10 available cups", evidence)
        self.assertIn("[total-WholeMilk] organic whole milk: 30 available cartons", evidence)
        self.assertIn("[total-Chickpeas] canned chickpeas: 75 available cans", evidence)
        selected = example.format_evidence(
            example.query_inventory(
                self.graph, product="Greek yogurt", storage_area="front dairy case",
            )
        )
        self.assertIn("6 available cups", selected)
        self.assertNotIn("[GreekYogurtBackroomStock]", selected)
        self.assertNotIn("10 available cups", selected)

    def test_cli_is_local_by_default(self):
        with (
            patch.object(example, "build_knowledge_graph", return_value=self.graph),
            patch.object(example, "OpenAI") as openai,
            redirect_stdout(io.StringIO()) as output,
        ):
            example.main(["--product", "Greek yogurt"])
        self.assertIn("Retrieved 2 inventory positions", output.getvalue())
        openai.assert_not_called()

    def test_no_results_skips_generation(self):
        with (
            patch.object(example, "build_knowledge_graph", return_value=self.graph),
            patch.object(example, "OpenAI") as openai,
            redirect_stdout(io.StringIO()) as output,
        ):
            example.main(["--mode", "expiring", "--supplier", "Harvest Pantry", "--generate"])
        self.assertIn("No inventory positions match", output.getvalue())
        openai.assert_not_called()

    def test_generation_receives_only_filtered_evidence_and_calculated_totals(self):
        with (
            patch.object(example, "build_knowledge_graph", return_value=self.graph),
            patch.object(example, "OpenAI") as openai,
            redirect_stdout(io.StringIO()) as output,
        ):
            client = openai.return_value.__enter__.return_value
            client.responses.create.return_value.output_text = "6 cups available [GreekYogurtDisplayStock]."
            example.main([
                "--product", "Greek yogurt", "--storage-area", "front dairy case", "--generate",
            ])
        request = client.responses.create.call_args.kwargs
        self.assertIn("[GreekYogurtDisplayStock]", request["input"])
        self.assertIn("[total-GreekYogurt]", request["input"])
        self.assertIn("6 available cups", request["input"])
        self.assertNotIn("[GreekYogurtBackroomStock]", request["input"])
        self.assertNotIn("[WholeMilkDisplayStock]", request["input"])
        self.assertNotIn("[ChickpeaShelfStock]", request["input"])
        self.assertIn("6 cups available [GreekYogurtDisplayStock].", output.getvalue())


if __name__ == "__main__":
    unittest.main()
