"""Regressions for support-matrix cell shape and required explanations."""

import unittest

from scripts.adhoc.audit_repository_support_matrix_20261212 import inspect


class SupportMatrixShapeTest(unittest.TestCase):
    def test_disabled_and_inapplicable_cells_require_an_explanation(self):
        for status, marker in (("disabled", "d"), ("not_applicable", "n")):
            label = "First: " + status.replace("_", " ")
            page = (
                '<table class="fleet-caps"><thead><tr><th>Mech</th><th>First</th></tr></thead>'
                f'<tbody><tr><th>Example</th><td><i class="{marker}" title="{label}" '
                f'aria-label="{label}"></i></td></tr></tbody></table>'
            )
            declaration = {"status": status}
            snapshot = {
                "capability_catalogue": {"first": {}},
                "mechs": {"Example": {"capabilities": {"first": declaration}}},
            }
            for reason in ({}, {"reason": None}, {"reason": "   "}):
                with self.subTest(status=status, reason=reason):
                    declaration.update(reason)
                    with self.assertRaisesRegex(ValueError, "Missing reason"):
                        inspect(page, snapshot)

    def test_adjacent_markers_cannot_share_one_cell(self):
        columns = ["first", "second"]
        snapshot = {
            "capability_catalogue": dict.fromkeys(columns),
            "mechs": {"Example": {"capabilities": {key: {"status": "enabled"} for key in columns}}},
        }
        markers = [
            f'<i class="e" title="{key.title()}: enabled" aria-label="{key.title()}: enabled"></i>'
            for key in columns
        ]
        start = ('<table class="fleet-caps"><thead><tr><th>Mech</th><th>First</th><th>Second</th>'
                 '</tr></thead><tbody><tr><th>Example</th>')
        end = '</tr></tbody></table>'
        valid = ''.join(f'<td>{marker}</td>' for marker in markers)
        self.assertEqual(inspect(start + valid + end, snapshot)["Example"]["enabled"], 2)
        merged = f'<td>{"".join(markers)}</td>'
        for cells in (merged, merged + "<td></td>"):
            with self.subTest(cells=cells), self.assertRaises(ValueError):
                inspect(start + cells + end, snapshot)
