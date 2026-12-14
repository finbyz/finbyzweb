from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from finbyzweb import flow_agents


class TestFlowAgents(IntegrationTestCase):
	def test_related_links_finder_searches_the_website_knowledge_base(self):
		with patch.object(flow_agents, "Knowledge", lambda title: SimpleNamespace(name=title)):
			(agent,) = flow_agents.agents()
		self.assertEqual(agent.name, "finbyzweb/related_links_finder")
		self.assertEqual(agent.knowledge[0].name, flow_agents.WEBSITE_KB)
		self.assertEqual([t.name for t in agent.tools], ["web_fetch"])
		self.assertIn("related_links", agent.instructions)

	def test_not_declared_without_the_knowledge_base(self):
		def refuse(title):
			frappe.throw("Set an embedding model in Flow Knowledge Settings")

		with patch.object(flow_agents, "Knowledge", refuse), patch.object(frappe, "log_error"):
			self.assertEqual(flow_agents.agents(), [])
