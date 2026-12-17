"""Regression tests for Groq tool-message serialization, empty results, and error handling."""

import json
import os
import shutil
import tempfile
import unittest

import langchain_groq.chat_models as groq_models
from langchain_core.messages import ToolMessage

import src.agent as agent_mod
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tools as tools


class TestToolsAndAgent(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
        )
        self.tmp_db = os.path.join(self.tmpdir, "tools_test.db")
        setup_db.DB_PATH = self.tmp_db
        tools.DB_PATH = self.tmp_db
        reviews_api.DB_PATH = self.tmp_db
        agent_mod.DB_PATH = self.tmp_db
        setup_db.create_database()

    def tearDown(self) -> None:
        (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
        ) = self.orig_paths
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_search_products_always_returns_non_empty_json_string(self) -> None:
        ok_raw = tools.search_products.invoke(
            {"keyword": "honey", "organic_only": True, "max_price": 500}
        )
        self.assertIsInstance(ok_raw, str)
        self.assertTrue(len(ok_raw) > 0)
        ok_data = json.loads(ok_raw)
        self.assertGreaterEqual(ok_data["count"], 3)

        # With demo reviews enabled, #1 (4.75) and any matching 4.5+ honey are returned
        rated_raw = tools.search_products.invoke(
            {"keyword": "honey", "organic_only": True, "max_price": 500, "min_rating": 4.5}
        )
        rated_data = json.loads(rated_raw)
        self.assertGreaterEqual(rated_data["count"], 1)
        self.assertTrue(any(p["id"] == 1 for p in rated_data["products"]))

        empty_raw = tools.search_products.invoke({"keyword": "unrefined", "category": "oil"})
        self.assertIsInstance(empty_raw, str)
        self.assertTrue(len(empty_raw) > 0)
        empty_data = json.loads(empty_raw)
        self.assertEqual(empty_data["count"], 0)
        self.assertEqual(empty_data["products"], [])
        self.assertIn("message", empty_data)

        under_1_raw = tools.search_products.invoke(
            {"category": "oil", "organic_only": True, "max_price": 1}
        )
        under_1_data = json.loads(under_1_raw)
        self.assertEqual(under_1_data["count"], 0)
        self.assertEqual(under_1_data["products"], [])

        bad_price = json.loads(
            tools.search_products.invoke({"min_price": 500, "max_price": 100})
        )
        self.assertEqual(bad_price["count"], 0)
        self.assertIn("min_price", bad_price["message"])

        bad_rating = json.loads(tools.search_products.invoke({"min_rating": 6.0}))
        self.assertEqual(bad_rating["count"], 0)
        self.assertIn("min_rating", bad_rating["message"])

    def test_search_and_order_handle_database_errors_cleanly(self) -> None:
        missing_db = os.path.join(self.tmpdir, "missing_subdir", "missing.db")
        tools.DB_PATH = missing_db

        search_err_raw = tools.search_products.invoke({"category": "oil"})
        self.assertIsInstance(search_err_raw, str)
        search_err = json.loads(search_err_raw)
        self.assertIn("error", search_err)

        order_err_raw = tools.place_order.invoke({"product_ids": [1]})
        self.assertIsInstance(order_err_raw, str)
        order_err = json.loads(order_err_raw)
        self.assertFalse(order_err["success"])
        self.assertIn("error", order_err)

    def test_place_order_valid_and_invalid_inputs(self) -> None:
        empty_res = json.loads(tools.place_order.invoke({"product_ids": []}))
        self.assertFalse(empty_res["success"])

        invalid_res = json.loads(tools.place_order.invoke({"product_ids": [1, 9999]}))
        self.assertFalse(invalid_res["success"])

        valid_res = json.loads(tools.place_order.invoke({"product_ids": [1, 2]}))
        self.assertTrue(valid_res["success"])
        self.assertEqual(len(valid_res["orders"]), 2)
        self.assertEqual(valid_res["total"], 828.0)

    def test_middleware_normalizes_empty_list_none_and_exceptions(self) -> None:
        class DummyRequest:
            def __init__(self, call_id: str, name: str) -> None:
                self.tool_call = {"id": call_id, "name": name, "args": {}}

        mw = agent_mod.ensure_valid_tool_message

        # Empty list content -> non-empty JSON string
        res_empty_list = mw.wrap_tool_call(
            DummyRequest("call_1", "search_products"),
            lambda req: ToolMessage(content=[], tool_call_id="call_1"),
        )
        self.assertIsInstance(res_empty_list.content, str)
        self.assertTrue(len(res_empty_list.content) > 0)
        self.assertEqual(res_empty_list.tool_call_id, "call_1")

        # Empty string content -> non-empty JSON string
        res_empty_str = mw.wrap_tool_call(
            DummyRequest("call_2", "search_products"),
            lambda req: ToolMessage(content="", tool_call_id=""),
        )
        self.assertIsInstance(res_empty_str.content, str)
        self.assertTrue(len(res_empty_str.content) > 0)
        self.assertEqual(res_empty_str.tool_call_id, "call_2")

        # Unhandled exception -> error ToolMessage with matching call_id
        def boom(req):
            raise RuntimeError("Simulated tool crash")

        res_exc = mw.wrap_tool_call(DummyRequest("call_3", "place_order"), boom)
        self.assertIsInstance(res_exc.content, str)
        self.assertIn("Simulated tool crash", res_exc.content)
        self.assertEqual(res_exc.tool_call_id, "call_3")

    def test_live_groq_agent_message_flow_and_consecutive_calls(self) -> None:
        if not os.getenv("GROQ_API_KEY"):
            self.skipTest("GROQ_API_KEY not configured")

        observed_tool_dicts: list[dict] = []
        orig_gen = groq_models.ChatGroq._generate

        def spy_generate(model_self, messages, stop=None, run_manager=None, **kwargs):
            for msg in messages:
                d = groq_models._convert_message_to_dict(msg)
                if d.get("role") == "tool":
                    observed_tool_dicts.append(d)
                    self.assertIsInstance(d["content"], str)
                    self.assertTrue(len(d["content"]) > 0)
                    self.assertTrue(bool(d.get("tool_call_id")))
            return orig_gen(model_self, messages, stop=stop, run_manager=run_manager, **kwargs)

        groq_models.ChatGroq._generate = spy_generate
        try:
            ag = agent_mod.build_agent()

            # 1. Exact failing query: "Find organic oil under ₹1"
            try:
                # 1. Exact failing query: "Find organic oil under ₹1"
                r_under_1 = agent_mod.chat(
                    ag, [{"role": "user", "content": "Find organic oil under ₹1"}]
                )
                self.assertIsInstance(r_under_1, str)
                self.assertTrue(len(r_under_1.strip()) > 0)

                # 2. "Give me unrefined organic oil" (zero-match or broadened search without 400 error)
                r_unrefined = agent_mod.chat(
                    ag, [{"role": "user", "content": "Give me unrefined organic oil"}]
                )
                self.assertIsInstance(r_unrefined, str)
                self.assertTrue(len(r_unrefined.strip()) > 0)
                self.assertNotIn("BadRequestError", r_unrefined)

                # 3. Successful search + multi-turn HITL cart/preview (no direct checkout bypass)
                convo = [
                    {"role": "user", "content": "Find organic honey under ₹500 with 4.5+ rating"}
                ]
                r_search = agent_mod.chat(ag, convo, session_id="live-test-session")
                self.assertIn("₹", r_search)
                convo.append({"role": "assistant", "content": r_search})
                convo.append({"role": "user", "content": "Add the first one to my cart and preview the order"})
                r_preview = agent_mod.chat(ag, convo, session_id="live-test-session")
                self.assertIn("₹", r_preview)

                self.assertGreaterEqual(len(observed_tool_dicts), 3)
            except agent_mod.GroqRateLimitError as exc:
                self.skipTest(f"Live Groq rate limit active: {exc}")
        finally:
            groq_models.ChatGroq._generate = orig_gen


if __name__ == "__main__":
    unittest.main()
