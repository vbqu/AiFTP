import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import agent
import aiftp_mcp as bridge
from app import App


class MCPTests(unittest.TestCase):
    def test_providers(self):
        messages = [{"role":"system","content":"JSON"}, {"role":"user","content":"hi"}]
        for provider, host, response in [
            ("Claude", "api.anthropic.com", {"content":[{"type":"text","text":"{}"}]}),
            ("Gemini", "generativelanguage.googleapis.com", {"candidates":[{"content":{"parts":[{"text":"{}"}]}}]}),
            ("OpenAI", "api.openai.com", {"choices":[{"message":{"content":"{}"}}]}),
            ("Ollama", "127.0.0.1:11434", {"message":{"content":"{}"}}),
        ]:
            with self.subTest(provider=provider), patch("agent.urllib.request.build_opener") as build:
                conn = build.return_value.open
                conn.return_value.__enter__.return_value.read.return_value=json.dumps(response).encode()
                self.assertEqual(agent.chat(provider,"test","hiddenkey",messages),{})
                req = conn.call_args.args[0]
                self.assertEqual(req.host,host)
                self.assertNotIn("hiddenkey",req.full_url+req.data.decode())
                self.assertEqual("hiddenkey" in str(req.headers),provider!="Ollama")

    def test_effort(self):
        messages = [{"role":"system","content":"JSON"}, {"role":"user","content":"hi"}]
        for provider, model, effort, fields, expected in [
            ("OpenAI","gpt-5.4","xhigh",["reasoning_effort"],"xhigh"),
            ("Claude","claude-sonnet-4-6","medium",["output_config","effort"],"medium"),
            ("Gemini","gemini-3.1-pro-preview","high",["generationConfig","thinkingConfig","thinkingLevel"],"HIGH"),
            ("Ollama","qwen3:8b","off",["think"],False),
            ("Ollama","gpt-oss:20b","low",["think"],"low"),
        ]:
            with self.subTest(provider=provider), patch("agent.urllib.request.build_opener") as build:
                conn = build.return_value.open
                conn.return_value.__enter__.return_value.read.return_value = b"{}"
                with self.assertRaises(ValueError):  # Empty response, inspect outgoing request.
                    agent.chat(provider,model,"key",messages,effort)
                value = json.loads(conn.call_args.args[0].data)
                for field in fields:
                    value = value[field]
                self.assertEqual(value,expected)
        with self.assertRaises(ValueError):
            agent.validate_effort("Claude","claude-haiku-4-5","max")

    def test_grants(self):
        app=App(mcp=True)
        with patch.object(bridge,"app",app):
            path="server.properties"
            original=app.w.fs.read(path).decode()
            args=dict(path=path,before=original,enable=True)
            self.assertEqual(bridge.list_shared(),[])
            with self.assertRaises(ValueError):
                bridge.read_shared(path)
            app.handle("share",args)
            key=bridge.list_shared()[0]["snapshot"]
            bridge.propose_edit(key,"20","40")
            self.assertEqual(app.w.fs.read(path).decode(),original)
            app.w.fs.files[path]=b"changed"
            with self.assertRaises(ValueError):
                app.handle("apply",dict(id=next(iter(app.w.pending))))
            self.assertEqual(bridge.list_shared(),[])
            with self.assertRaises(ValueError):
                app.handle("share",args)
            app.w.fs.files[path]=b"password: secret"
            with self.assertRaises(ValueError):
                app.handle("share",dict(args,before="password: secret"))
            app.handle("disconnect",{})
            app.handle("share",args)
            app.handle("share",dict(args,enable=False))
            self.assertFalse(bridge.list_shared())
            app.handle("share",args)
            app.handle("disconnect",{})
            self.assertFalse(bridge.list_shared())

    def test_stdio(self):
        asyncio.run(self.exchange())

    async def exchange(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Replace only the OS browser opener, keeping the real stdio and HTTP servers.
            script = """import runpy,webbrowser,sys,pathlib
out=pathlib.Path(sys.argv[1])
webbrowser.open=lambda url: out.write_text(url)
runpy.run_module('aiftp_mcp',run_name='__main__')"""
            endpoint=Path(tmp)/"session"
            params=StdioServerParameters(command=sys.executable,args=["-c",script,str(endpoint)])
            async with stdio_client(params) as (r,w), ClientSession(r,w) as client:
                await client.initialize()
                self.assertEqual({t.name for t in (await client.list_tools()).tools},
                    {"open_workspace","list_shared","read_shared","propose_edit"})
                result=await client.call_tool("open_workspace",{})
                self.assertFalse(result.isError)
                url=endpoint.read_text()
                self.assertNotIn(url.split("#")[1],str(result))
                if __import__("os").getenv("MCP_BROWSER"):
                    await self.browser(client,url)

    async def browser(self,client,url):
        import os
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page=await browser.new_page()
            page.set_default_timeout(6500)
            await page.goto(url)
            await page.click("#model")
            for provider in ["Claude","Gemini","OpenAI","Ollama"]:
                await page.select_option("#service",provider)
                self.assertEqual(await page.is_visible("#key"),provider!="Ollama")
            await page.click("#close")
            await page.locator("#files").get_by_text("server.properties",exact=True).first.click()
            page.once("dialog",lambda d:d.accept())
            await page.click("#share")
            await page.wait_for_selector("#dialog",state="hidden")
            files=await client.call_tool("list_shared",{})
            snapshot=json.loads(files.content[0].text)["snapshot"]
            result=await client.call_tool("read_shared",dict(snapshot=snapshot))
            self.assertIn("max-players=20",result.content[0].text)
            proposal=await client.call_tool("propose_edit",dict(snapshot=snapshot,find="max-players=20",replacement="max-players=45"))
            self.assertFalse(proposal.isError)
            await page.click("#pending button")
            self.assertIn("+max-players=45",await page.inner_text("#diff"))
            await page.click("#apply")
            await page.wait_for_selector("#dialog",state="hidden")
            self.assertTrue((await client.call_tool("read_shared",dict(snapshot=snapshot))).isError)
            await page.locator("#files").get_by_text("server.properties",exact=True).first.click()
            self.assertIn("max-players=45",await page.input_value("#editor"))
            await browser.close()
