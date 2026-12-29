import json
import unittest
from unittest.mock import patch

from mcp import types
from mcp.shared.memory import create_connected_server_and_client_session

from redash_mcp_pilot.server.app import mcp_server


# Each group describes the strongest effect a call can have.
_READ_ONLY = (
    "test_connection",
    "list_data_sources",
    "get_query",
    "list_queries",
    "get_query_tags",
    "get_query_result",
    "list_query_results",
    "get_visualization",
    "list_dashboards",
    "get_dashboard",
    "list_my_queries",
    "list_my_dashboards",
    "list_my_favorite_queries",
    "list_my_favorite_dashboards",
    "list_archived_queries",
)
_ADDITIVE = (
    "get_schema",
    "create_query",
    "fork_query",
    "create_visualization",
    "create_dashboard",
    "add_widget",
)
_MUTATES_EXISTING_STATE = (
    "update_query",
    "delete_query",
    "set_query_parameters",
    "execute_query",
    "execute_sql",
    "update_visualization",
    "update_dashboard",
    "delete_dashboard",
    "update_widget",
    "set_widget_parameters",
    "favorite_query",
    "favorite_dashboard",
    "restore_query",
    "restore_dashboard",
    "screenshot_dashboard",
    "screenshot_visualization",
)
_HARD_DELETES = ("delete_visualization", "remove_widget")
_HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


class TestToolAnnotations(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        backend = patch(
            "redash_mcp_pilot.client.api_request",
            side_effect=AssertionError("Unexpected Redash request"),
        )
        backend.start()
        self.addCleanup(backend.stop)

    async def test_tools_list_exposes_expected_annotations(self):
        groups = (
            (_READ_ONLY, (True, False, True, True)),
            (_ADDITIVE, (False, False, False, True)),
            (_MUTATES_EXISTING_STATE, (False, True, False, True)),
            (_HARD_DELETES, (False, True, True, True)),
            (("redash_help",), (True, False, True, False)),
        )
        expected = {
            name: dict(zip(_HINTS, hints))
            for names, hints in groups
            for name in names
        }
        async with create_connected_server_and_client_session(mcp_server._mcp_server) as session:
            result = await session.send_request(
                types.ClientRequest(types.ListToolsRequest(method="tools/list")), types.Result
            )
        tools = result.model_dump()["tools"]
        self.assertEqual(len(tools), 40)
        self.assertCountEqual([tool["name"] for tool in tools], expected.keys())
        for tool in tools:
            with self.subTest(tool=tool["name"]):
                annotations = tool["annotations"]
                self.assertEqual(annotations, expected[tool["name"]])
                for field in _HINTS:
                    self.assertIs(type(annotations[field]), bool, field)

    async def test_representative_input_schemas(self):
        # Each value lists required fields and optional fields with their defaults.
        schemas = {
            "test_connection": ({}, {}),
            "create_query": (
                {"name": "string", "sql": "string", "data_source_id": "integer"},
                {"description": ("string", ""), "tags": ("string", "")},
            ),
            "update_query": (
                {"query_id": "integer"},
                {
                    "name": ("string", ""),
                    "sql": ("string", ""),
                    "description": ("string", ""),
                    "tags": ("string", ""),
                },
            ),
            "set_query_parameters": (
                {"query_id": "integer", "parameters": "string"},
                {"merge": ("boolean", True), "confirm_replace": ("boolean", False)},
            ),
            "delete_query": ({"query_id": "integer"}, {}),
            "remove_widget": ({"widget_id": "integer"}, {}),
            "execute_query": (
                {"query_id": "integer"}, {"parameters": ("string", "")},
            ),
            "execute_sql": (
                {"data_source_id": "integer", "sql": "string"},
                {"parameters": ("string", ""), "safety": ("string", "warn"), "max_rows": ("integer", 5)},
            ),
            "screenshot_visualization": (
                {"query_id": "integer", "visualization_id": "integer"},
                {"width": ("integer", 1400)},
            ),
            "redash_help": ({}, {"category": ("string", "")}),
        }
        async with create_connected_server_and_client_session(mcp_server._mcp_server) as session:
            listed = await session.list_tools()
        tools = {tool.name: tool for tool in listed.tools}
        for name, (required, optional) in schemas.items():
            with self.subTest(tool=name):
                schema = tools[name].inputSchema
                properties = schema["properties"]
                self.assertEqual(schema["type"], "object")
                self.assertCountEqual(schema.get("required", []), required)
                self.assertEqual(properties.keys(), required.keys() | optional.keys())
                for field, field_type in required.items():
                    self.assertEqual(properties[field]["type"], field_type)
                    self.assertNotIn("default", properties[field])
                for field, (field_type, default) in optional.items():
                    self.assertEqual(properties[field]["type"], field_type)
                    self.assertEqual(properties[field]["default"], default)

    async def _call(self, name, arguments=None):
        async with create_connected_server_and_client_session(mcp_server._mcp_server) as session:
            return await session.call_tool(name, arguments or {})

    def _result(self, result):
        self.assertFalse(result.isError, result.content)
        self.assertEqual(len(result.content), 1)
        self.assertEqual(result.content[0].type, "text")
        return json.loads(result.content[0].text)

    async def test_read_only_tool(self):
        with patch("redash_mcp_pilot.tools.datasource.get", return_value={"user": {"name": "Analyst"}}) as get:
            result = self._result(await self._call("test_connection"))
        get.assert_called_once_with("/session")
        self.assertEqual(result, {"status": "ok", "user": "Analyst"})

    async def test_create_tool(self):
        created = {"id": 7, "name": "Daily", "data_source_id": 2}
        with patch("redash_mcp_pilot.tools.query.post", return_value=created) as post:
            result = self._result(await self._call("create_query", {
                "name": "Daily", "sql": "SELECT 1", "data_source_id": 2, "tags": "one, two",
            }))
        post.assert_called_once_with("/queries", {
            "name": "Daily", "query": "SELECT 1", "data_source_id": 2,
            "description": "", "tags": ["one", "two"],
        })
        self.assertIn("execute_query(query_id=7)", result.pop("hint"))
        self.assertEqual(result, created)

    async def test_update_tool(self):
        updated = {"id": 7, "name": "Renamed", "query": "SELECT 1", "data_source_id": 2, "tags": []}
        with patch("redash_mcp_pilot.tools.query.post", return_value=updated) as post:
            result = self._result(await self._call("update_query", {"query_id": 7, "name": "Renamed"}))
        post.assert_called_once_with("/queries/7", {"name": "Renamed"})
        self.assertIn("execute_query(query_id=7)", result.pop("hint"))
        self.assertEqual(result, updated)

    async def test_archive_and_hard_delete_tools(self):
        with patch("redash_mcp_pilot.tools.query.delete") as archive:
            result = self._result(await self._call("delete_query", {"query_id": 7}))
        archive.assert_called_once_with("/queries/7")
        self.assertEqual(result, {"query_id": 7, "status": "archived"})

        with patch("redash_mcp_pilot.tools.dashboard.delete") as delete:
            result = self._result(await self._call("remove_widget", {"widget_id": 8}))
        delete.assert_called_once_with("/widgets/8")
        self.assertEqual(result, {"deleted": 8})

    async def test_execute_sql_keeps_strict_guard(self):
        with patch("redash_mcp_pilot.tools.execution.post") as post:
            result = await self._call("execute_sql", {
                "data_source_id": 2, "sql": "DROP TABLE example", "safety": "strict",
            })
        post.assert_not_called()
        self.assertTrue(result.isError)
        self.assertIn("DROP", result.content[0].text)

    async def test_execution_tools_keep_request_and_result_shapes(self):
        sql = "SELECT 1 AS value LIMIT 1"
        response = {"query_result": {"id": 9, "data": {
            "columns": [{"name": "value"}], "rows": [{"value": 1}],
        }}}
        expected = {
            "query_result_id": 9, "query_sql": sql, "columns": ["value"],
            "row_count": 1, "rows_preview": [{"value": 1}],
        }
        with patch("redash_mcp_pilot.tools.execution.post", return_value=response) as post:
            result = self._result(await self._call("execute_sql", {"data_source_id": 2, "sql": sql}))
        post.assert_called_once_with("/query_results", {"data_source_id": 2, "query": sql, "max_age": 0})
        self.assertGreaterEqual(result.pop("elapsed_seconds"), 0)
        self.assertEqual(result, expected)

        query = {"name": "Daily", "query": sql}
        with (
            patch("redash_mcp_pilot.tools.execution.get", return_value=query) as get,
            patch("redash_mcp_pilot.tools.execution.post", return_value=response) as post,
        ):
            result = self._result(await self._call("execute_query", {"query_id": 7}))
        get.assert_called_once_with("/queries/7")
        post.assert_called_once_with("/queries/7/results", {"max_age": 0})
        self.assertGreaterEqual(result.pop("elapsed_seconds"), 0)
        self.assertEqual(result, {**expected, "query_id": 7, "query_name": "Daily"})

    async def test_local_help_tool(self):
        with patch("redash_mcp_pilot.tools.help.playwright_available", return_value=False):
            result = self._result(await self._call("redash_help"))
        self.assertEqual(result["total_tools"], 40)
        self.assertFalse(result["categories"]["screenshot"]["available"])
        self.assertEqual(
            set(result), {"version", "total_tools", "categories", "hint", "recommended_categories"}
        )
