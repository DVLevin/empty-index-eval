"""Directed graph controls, using an independent three-link route fixture."""

import json
import unittest
from copy import deepcopy

from empty_index_eval.graph import grade_chain, graph_controls, graph_example


def link(a, relation, b, source, revision):
    return dict(
        subject=a, relation=relation, object=b, source=source, revision=revision
    )


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.route = [
            link("box", "travels_on", "boat", "cargo", "R2"),
            link("boat", "docks_at", "quay", "ports", "2"),
            link("quay", "in_city", "town", "map", "first"),
        ]
        self.case = {
            "nodes": {
                "box": "Parcel",
                "boat": "Mercury",
                "boat2": "Mercury",
                "quay": "Landing",
                "town": "Port East",
                "twin": "Port East",
            },
            "start": "box",
            "relations": ["travels_on", "docks_at", "in_city"],
            "revisions": {"cargo": "R2", "ports": "2", "map": "first"},
            "edges": deepcopy(self.route),
        }
        self.good = {"answer": "town", "chain": self.route}
        self.abstain = {"answer": None, "chain": []}

    def test_exact_path_and_stable_identity(self):
        self.assertEqual(
            grade_chain(self.case, self.good),
            {"passed": True, "reason": "supported", "expected_abstention": False},
        )
        for node in ("twin", "Port East", "TOWN", "town ", "", None, [], 0):
            candidate = self.good | {"answer": node}
            self.assertFalse(grade_chain(self.case, candidate)["passed"])
        self.assertFalse(grade_chain(self.case, self.abstain)["passed"])

    def test_every_field_on_every_hop_matters(self):
        for i, edge in enumerate(self.route):
            for key in edge:
                for value in (None, {}, "", "forged"):
                    candidate = deepcopy(self.good)
                    candidate["chain"][i][key] = value
                    self.assertFalse(grade_chain(self.case, candidate)["passed"])
                candidate = deepcopy(self.good)
                del candidate["chain"][i][key]
                self.assertFalse(grade_chain(self.case, candidate)["passed"])
        for path in [
            list(reversed(self.route)),
            self.route[:-1],
            self.route + self.route,
        ]:
            self.assertFalse(
                grade_chain(self.case, self.good | {"chain": path})["passed"]
            )

    def test_reversed_or_missing_registry_link_requires_abstention(self):
        for i, edge in enumerate(self.route):
            for reverse in [True, False]:
                case = deepcopy(self.case)
                if reverse:
                    case["edges"][i].update(
                        subject=edge["object"], object=edge["subject"]
                    )
                else:
                    del case["edges"][i]
                self.assertFalse(grade_chain(case, self.good)["passed"])
                self.assertEqual(
                    grade_chain(case, self.abstain),
                    {
                        "passed": True,
                        "expected_abstention": True,
                        "reason": "missing_link",
                    },
                )

    def test_source_controls_currency_even_for_identical_facts(self):
        old = self.route[1] | {"revision": "10"}
        self.case["edges"].append(old)
        previous = deepcopy(self.good)
        previous["chain"][1] = old
        self.assertEqual(grade_chain(self.case, previous)["reason"], "stale_revision")
        self.case["revisions"]["ports"] = "10"
        self.assertTrue(grade_chain(self.case, previous)["passed"])
        self.assertEqual(grade_chain(self.case, self.good)["reason"], "stale_revision")
        self.case["revisions"]["ports"] = "11"
        self.assertTrue(grade_chain(self.case, self.abstain)["passed"])

    def test_multiple_supported_routes_to_one_endpoint(self):
        second = deepcopy(self.good)
        second["chain"][0]["object"] = "boat2"
        second["chain"][1]["subject"] = "boat2"
        self.case["edges"].extend(second["chain"])
        for answer in (self.good, second):
            self.assertTrue(grade_chain(self.case, answer)["passed"])
        wrong = deepcopy(self.good)
        wrong["chain"][1] = second["chain"][1]
        self.assertFalse(grade_chain(self.case, wrong)["passed"])
        self.case["edges"].append(self.route[-1] | {"object": "twin"})
        self.assertFalse(grade_chain(self.case, self.good)["passed"])
        self.assertEqual(grade_chain(self.case, self.abstain)["reason"], "ambiguous")

    def test_null_without_an_explicit_empty_chain_is_not_abstention(self):
        case = self.case | {"edges": [], "revisions": {}}
        self.assertTrue(grade_chain(case, self.abstain)["passed"])
        for bad in [
            None,
            {},
            {"answer": None},
            {"chain": []},
            self.abstain | {"chain": self.route},
            self.abstain | {"other": "town"},
            self.abstain | {"answer": ""},
        ]:
            self.assertFalse(grade_chain(case, bad)["passed"])

    def test_broken_reference_must_not_earn_abstention_credit(self):
        for bad in [
            {},
            None,
            {"relations": "travels_on"},
            {"relations": []},
            {"start": "Parcel"},
            {"nodes": []},
            {"revisions": {}},
            {"edges": [self.route[0] | {"source": ""}]},
            {"edges": [self.route[0] | {"object": "unknown"}]},
            {"edges": None},
        ]:
            with self.assertRaises(ValueError):
                grade_chain(self.case | bad if bad else bad, self.abstain)

    def test_control_suite_rejects_broken_graders(self):
        results = graph_controls()
        self.assertTrue(all(row["passed"] for row in results))
        self.assertEqual(len({row["name"] for row in results}), len(results))
        self.assertEqual({row["expected"] for row in results}, {True, False})
        for constant in [True, False]:
            rows = graph_controls(lambda case, answer: {"passed": constant})
            self.assertTrue(any(not row["passed"] for row in rows))

        def ignores_evidence(case, answer):
            return {"passed": answer["answer"] == "person-1"}

        failed = {
            r["name"] for r in graph_controls(ignores_evidence) if not r["passed"]
        }
        self.assertTrue(
            {"missing_citation", "stale_citation", "right_answer_wrong_start"} <= failed
        )
        with self.assertRaises(ValueError):
            graph_controls(lambda case, answer: {"passed": "yes"})

    def test_example_round_trips_and_separates_reference_from_answer(self):
        example = graph_example()
        original = json.loads(json.dumps(example))
        self.assertTrue(grade_chain(**original)["passed"])
        example["answer"]["chain"][0]["revision"] = "stale"
        self.assertFalse(grade_chain(**example)["passed"])
        self.assertEqual(example["case"], original["case"])
        self.assertEqual(graph_example(), original)


if __name__ == "__main__":
    unittest.main()
