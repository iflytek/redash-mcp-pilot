#!/usr/bin/env python3
"""Unit tests — no Redash backend required."""

import unittest

from redash_mcp_pilot.tools.query import _validate_and_normalize, _normalize_parameter
from redash_mcp_pilot.tools.execution import check_sql_safety
from redash_mcp_pilot.tools.dashboard import _build_dashboard_mappings


class TestParameterValidation(unittest.TestCase):
    def test_enum_array_rejected(self):
        with self.assertRaises(ValueError):
            _validate_and_normalize([
                {"name": "platform", "type": "enum", "enumOptions": ["Android", "iOS"], "value": "Android"},
            ])

    def test_enum_string_kept(self):
        params = _validate_and_normalize([
            {"name": "platform", "type": "enum", "enumOptions": "Android\niOS"},
        ])
        self.assertEqual(params[0]["enumOptions"], "Android\niOS")

    def test_empty_enum_options_rejected(self):
        with self.assertRaises(ValueError):
            _validate_and_normalize([{"name": "p", "type": "enum", "enumOptions": ""}])

    def test_invalid_type_rejected(self):
        with self.assertRaises(ValueError):
            _validate_and_normalize([{"name": "p", "type": "bogus"}])

    def test_default_value_outside_options_rejected(self):
        with self.assertRaises(ValueError):
            _validate_and_normalize([
                {"name": "p", "type": "enum", "enumOptions": "A\nB", "value": "C"},
            ])

    def test_query_type_requires_query_id(self):
        with self.assertRaises(ValueError):
            _validate_and_normalize([{"name": "p", "type": "query"}])

    def test_no_default_value_injected(self):
        # merge semantics rely on NOT injecting value=None for unspecified fields
        params = _validate_and_normalize([{"name": "p", "type": "text"}])
        self.assertNotIn("value", params[0])

    def test_normalize_parameter_fills_defaults_for_display(self):
        p = _normalize_parameter({"name": "p", "type": "text"})
        self.assertEqual(p["title"], "p")
        self.assertIsNone(p["value"])

    def test_missing_name_rejected(self):
        with self.assertRaises(ValueError):
            _validate_and_normalize([{"type": "text"}])


class TestSqlSafetyGuard(unittest.TestCase):
    def test_strict_blocks_drop(self):
        with self.assertRaises(ValueError):
            check_sql_safety("DROP TABLE x", "strict")

    def test_strict_blocks_delete_without_where(self):
        with self.assertRaises(ValueError):
            check_sql_safety("DELETE FROM x", "strict")

    def test_warn_allows_but_warns(self):
        warnings = check_sql_safety("TRUNCATE TABLE x", "warn")
        self.assertTrue(any("TRUNCATE" in w for w in warnings))

    def test_off_disables_checks(self):
        self.assertEqual(check_sql_safety("DROP TABLE x", "off"), [])

    def test_select_with_limit_no_warnings(self):
        self.assertEqual(check_sql_safety("SELECT a FROM t LIMIT 10", "warn"), [])

    def test_missing_limit_hint(self):
        warnings = check_sql_safety("SELECT a FROM t", "warn")
        self.assertTrue(any("LIMIT" in w for w in warnings))

    def test_comment_not_treated_as_dangerous(self):
        # "-- DROP TABLE x" inside a comment should not trigger strict mode
        check_sql_safety("SELECT a FROM t LIMIT 1 -- DROP TABLE x", "strict")


class TestWidgetMappings(unittest.TestCase):
    def test_new_mapping_created(self):
        m = _build_dashboard_mappings(["a", "b"])
        self.assertEqual(set(m), {"a", "b"})
        self.assertEqual(m["a"]["type"], "dashboard-level")
        self.assertEqual(m["a"]["mapTo"], "a")

    def test_existing_mapping_preserved(self):
        old = {"a": {"name": "a", "type": "dashboard-level", "mapTo": "a", "title": "Custom", "value": "x"}}
        m = _build_dashboard_mappings(["a", "b"], old)
        self.assertEqual(m["a"]["title"], "Custom")
        self.assertIn("b", m)


if __name__ == "__main__":
    unittest.main()
