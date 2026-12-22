from unittest import TestCase
from unittest.mock import patch

import frappe

from finbyzweb import hub_functions


class TestRelatedLinks(TestCase):
	def candidates(self, passages, published):
		with (
			patch("finbyzai.hub.knowledge.retrieve", return_value=passages),
			patch.object(frappe, "get_all", return_value=published),
		):
			return hub_functions.add_link_candidates({"title": "Batch", "page_url": "https://finbyz.tech/batch/", "content": "<p>Batch <b>costing</b></p>"})

	def test_only_other_published_pages_are_offered(self):
		passages = [{"url": f"https://finbyz.tech{route}", "text": "Some  text"} for route in ("/batch", "/", "/contact", "/costing", "/costing", "/gone")]
		result = self.candidates(passages, [("/costing", "Costing")])
		self.assertEqual(result["candidates"], "- /costing: Costing. Some text")
		self.assertEqual(result["content"], "Batch costing")

	def test_no_pages_found_is_an_error_and_not_an_invented_link(self):
		with self.assertRaises(frappe.ValidationError):
			self.candidates([], [])
