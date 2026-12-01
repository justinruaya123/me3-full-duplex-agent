import os
import shutil
import unittest
from unittest.mock import patch

from me3.website import syntax_check


@unittest.skipUnless(os.name == "nt", "Windows Node environment")
class PortableSyntaxTests(unittest.IsolatedAsyncioTestCase):
    async def test_packaged_node_can_validate_javascript_without_system_tools_on_path(self):
        node = os.environ.get("ME3_NODE") or shutil.which("node")
        self.assertIsNotNone(node, "Expected the installed Beemo Node runtime")
        with patch.dict(os.environ, {"PATH": os.path.dirname(node), "SystemRoot": os.environ["SystemRoot"]}, clear=True):
            await syntax_check(node, "const tensor = [1, 2];")
            with self.assertRaisesRegex(ValueError, "syntax"):
                await syntax_check(node, "const tensor = ;")
