import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from cerune_luve import create_server, read_guides, GUIDES


def start(*args):
    return Client(StdioServerParameters(command=sys.executable,
                  args=["-m", "cerune_luve", *map(str, args)]), read_timeout_seconds=40)


class Guides(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        for guide in GUIDES:
            for lang in ("ja", "en"):
                path = self.root / f"{guide}.{lang}.md"
                path.parent.mkdir(exist_ok=True)
                path.write_text(f"# {guide}\n検索 {lang} Test\n", encoding="utf-8")
        (self.root / "private.md").write_text("excluded")

    @unittest.skipUnless(os.environ.get('CERUNE_BIN'), 'needs Cerune')
    async def test_only_fixed_files_and_literal_queries(self):
        server = create_server(self.root, Path(os.environ['CERUNE_BIN']))
        (self.root / "reference/language.ja.md").write_text("changed")
        async with Client(server) as client:
            docs = await client.list_resources()
            self.assertEqual(len(docs.resources), 10)
            body = await client.read_resource("cerune://docs/reference/language.ja.md")
            self.assertIn("検索", body.contents[0].text)
            tools = await client.list_tools()
            self.assertEqual([t.name for t in tools.tools], ["cerune_search"])
            for query in ("excluded", ".*", "../private.md"):
                found = await client.call_tool("cerune_search", {"query":query})
                self.assertEqual(found.structured_content, {"hits":[]})
            result = await client.call_tool("cerune_search", {"query":"TEST", "language":"en"})
            hits = result.structured_content["hits"]
            self.assertEqual(len(hits),5)
            self.assertTrue(all(x["line"] == 2 and x["uri"].endswith(".en.md") for x in hits))
            bad = await client.call_tool("cerune_search", {"query":"x"*129})
            self.assertEqual(bad.structured_content, {"error":"invalid-query"})

    def test_incomplete_configuration_and_oversize_guide(self):
        with self.assertRaises(ValueError):
            create_server(self.root, plan=self.root)
        (self.root / "reference/cli.en.md").write_bytes(b"x" * 1048577)
        with self.assertRaises(ValueError):
            read_guides(self.root)

    async def test_stdio_docs_only(self):
        async with start("--docs",self.root) as client:
            self.assertEqual(len((await client.list_resources()).resources),10)
            self.assertEqual(len((await client.list_tools()).tools),0)

    async def test_changed_compiler_is_rejected(self):
        binary = self.root / "compiler"
        binary.write_bytes(b"first")
        server = create_server(self.root, binary)
        binary.write_bytes(b"second")
        async with Client(server) as client:
            result = await client.call_tool("cerune_search", {"query":"guide"})
            self.assertEqual(result.structured_content, {"error":"compiler-changed"})


@unittest.skipUnless(os.environ.get("CERUNE_BIN"), "set CERUNE_BIN, CERUNE_DOCS and PALETTA_PLAN")
class Integration(unittest.IsolatedAsyncioTestCase):
    def test_lookup_on_every_route(self):
        from cerune_luve import lookup
        binary = Path(os.environ["CERUNE_BIN"]).resolve()
        for route in ("hir","mir","ssa","vm"):
            for mode, term, expected in [("case","abc",[2]),("case","ABc",[]),
                                        ("find","AbC",[0,2]),("find","海",[1])]:
                data = ["ABC 海色" if term != "海" else "ABC", "海", "abc", ""]
                self.assertEqual(lookup(binary, mode, term, data, route), expected)
            self.assertEqual(lookup(binary, "find", "a", ["a"]*13, route), list(range(12)))

    async def test_stdio_with_real_cerune(self):
        docs = Path(os.environ["CERUNE_DOCS"]).resolve()
        plan = Path(os.environ["PALETTA_PLAN"]).resolve()
        async with start("--docs", docs, "--plan", plan, "--compiler", os.environ["CERUNE_BIN"]) as client:
            self.assertEqual(len((await client.list_tools()).tools), 3)
            result = await client.call_tool("cerune_search", {"query":"print"})
            self.assertTrue(result.structured_content["hits"])
            cases = await client.call_tool("paletta_cases", {})
            self.assertEqual(cases.structured_content["cases"], ["stop","sum"])
            for key in ("missing", "Sum", "../sum", "--file-root", "sum\n", "stop; echo hidden"):
                refused = await client.call_tool("paletta_verify", {"name":key})
                self.assertEqual(refused.structured_content, {"error":"unknown-case"})
            for name in ("sum","stop"):
                result = await client.call_tool("paletta_verify", {"name":name})
                record = result.structured_content
                self.assertTrue(record["passed"], record)
                self.assertEqual(len(record["routes"]),4)
                text = json.dumps(record, ensure_ascii=False)
                self.assertNotIn("海", text)
                self.assertNotIn(str(plan.parent), text)
                if name == "stop":
                    self.assertEqual(record["routes"][0]["stop"]["code"],"division-by-zero")
