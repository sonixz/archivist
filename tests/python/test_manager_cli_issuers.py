"""`archivist issuers` (Loop 014), each command run as its own process: an issuer is made and its token printed
once; the two requests of a program that gives each agent its own access are sent with the token as it was printed;
the lists show who made what and never a token; revoking an issuer revokes the users it made, or keeps them."""
import json
import unittest
import urllib.error
import urllib.request

from tests.python.manager_support import mcp, tool
from tests.python.test_manager_cli import CommandCase


def send(method: str, url: str, token: str, body: dict | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


class IssuerCommandsTests(CommandCase, unittest.TestCase):
    def test_1_an_issuer_is_made_used_as_printed_listed_and_revoked(self):
        self.ok("projects", "create", "Field notes")
        mcp_url = self.js("status")["projects"][0]["mcp_url"]
        self.assertEqual(self.ok("issuers", "list", "field-notes").strip(), "No issuer yet: archivist issuers add <project> <name>")
        text = self.ok("issuers", "add", "field-notes", "Agent launcher")
        self.assertIn("shown once", text)
        self.assertIn("up to the level propose_items (reads, proposes items), at most 20 live at once", text)
        self.assertIn("Their proposals wait for your approval", text)
        token = next(ln.strip() for ln in text.splitlines() if ln.strip().startswith("sbiss_"))
        base = mcp_url[:-len("/mcp")]
        self.assertIn(f"  POST   {base}/mcp/clients ", text)
        self.assertIn(f"  DELETE {base}/mcp/clients/<id>", text)

        status, access = send("POST", f"{base}/mcp/clients", token, {"name": "launcher · session one", "level": "propose_items"})
        self.assertEqual(status, 200, access)
        self.assertEqual(tool(mcp_url, access["token"], "overview")["items"], 0, "a real MCP call with the access it made")
        self.assertEqual(send("POST", f"{base}/mcp/clients", token, {"name": "wider", "level": "propose_changes"})[0], 403)
        self.assertEqual(send("GET", f"{base}/mcp/clients", token)[0], 401)

        listing = self.ok("issuers", "list", "field-notes")
        self.assertRegex(listing, r"Agent launcher\s+i\w+\s+propose_items\s+no\s+1\s+20\s+1\s+1\s+20\d\d-")
        self.assertNotIn("sbiss_", listing)
        row = self.js("issuers", "list", "field-notes")[0]
        self.assertEqual((row["name"], row["level"], row["trusted"], row["limit"], row["live"], row["made"], row["refused"]),
                         ("Agent launcher", "propose_items", False, 20, 1, 1, 1))
        self.assertIn("propose_changes is wider", row["last_refusal"])
        self.assertNotIn("token", row)
        users = self.js("users", "list", "field-notes")
        self.assertEqual([(u["name"], u["level"], u["trusted"], u["issuer"]) for u in users],
                         [("launcher · session one", "propose_items", False, "Agent launcher")])

        second = self.js("issuers", "add", "field-notes", "Second", "--level", "read", "--trusted", "--limit", "2")
        self.assertEqual((second["level"], second["trusted"], second["limit"], second["url"]), ("read", True, 2, base))
        kept = send("POST", f"{base}/mcp/clients", second["token"], {"name": "kept", "level": "read"})[1]
        self.assertIn("from 1 to 500", self.fails("issuers", "add", "field-notes", "Third", "--limit", "0"))
        self.assertIn("no issuer", self.fails("issuers", "revoke", "field-notes", "nobody"))
        self.fails("issuers", "add", "field-notes", code=2)

        out = self.ok("issuers", "revoke", "field-notes", "Agent launcher")
        self.assertIn("its token is refused from now on; the users it made are revoked with it (1 were live)", out)
        self.assertEqual(mcp(mcp_url, access["token"], "tools/list")[0], 401)
        self.assertEqual(send("POST", f"{base}/mcp/clients", token, {"name": "after", "level": "read"})[0], 401)
        out = self.js("issuers", "revoke", "field-notes", second["id"], "--keep-users")
        self.assertEqual((out["users_revoked"], out["users_kept"]), ([], [kept["id"]]))
        self.assertEqual(mcp(mcp_url, kept["token"], "tools/list")[0], 200, "kept: it still answers")
        self.assertEqual(self.js("issuers", "list", "field-notes"), [])
        self.assertEqual([u["issuer"] for u in self.js("users", "list", "field-notes")], ["Second"])

        everything = "\n".join(self.outputs)
        self.assertEqual((everything.count(token), everything.count(second["token"])), (1, 1), "each printed once")
        self.assertNotIn(access["token"], everything)


if __name__ == "__main__":
    unittest.main()
