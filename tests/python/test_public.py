"""Nothing that should not be published is in the tracked files, and the links of the documents lead somewhere.

The check reads every tracked file for a path of the machine that built the repository, a key-shaped string, a
cloud vendor's name or words about selling, and French speech between « and » (the owner's words were removed on
2026-12-01). The samples below are assembled from pieces so that this file passes the check it tests.

The links: every relative link and picture of the Markdown files at the root and under docs/, and of index.html,
must lead to a tracked file. An address on the web is not fetched; of a link with an anchor only the file is checked.
"""
import posixpath
import re
import shutil
import subprocess
import sys
import unittest

from tests.python.engine_process import REPO

sys.path.insert(0, str(REPO / "tools"))
import check_public  # noqa: E402

GIT = shutil.which("git")
TRACKED = bool(GIT) and (REPO / ".git").exists()


@unittest.skipUnless(TRACKED, "needs git and a checkout: the check reads the tracked files")
class TrackedFiles(unittest.TestCase):
    def test_the_tracked_files_hold_nothing_private(self):
        found = check_public.check()
        self.assertEqual(found, [], "tools/check_public.py found:\n" + "\n".join(found))

    def test_the_command_says_so_and_exits_zero(self):
        done = subprocess.run([sys.executable, str(REPO / "tools" / "check_public.py")], capture_output=True,
                              text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Nothing found", done.stdout)


class Rules(unittest.TestCase):
    def rules(self, text: str, path: str = "docs/sample.md") -> list[str]:
        return [rule for _line, rule, _shown in check_public.check_text(path, text)]

    def test_a_path_of_the_build_machine(self):
        for sample in ("/mnt" + "/c/somewhere/file", "/tmp" + "/claude-1000/x",
                       "cd /home" + "/jeanne/project"):
            self.assertEqual(self.rules(sample), ["machine"], sample)

    def test_a_placeholder_home_and_a_scratch_home_pass(self):
        for sample in ("/home" + "/you/archivist", "<tmp>/home" + "/data/second_brain.sqlite3",
                       "/tmp/archivist-shots-abc123/archivist", "$HOME/.local/share/archivist"):
            self.assertEqual(self.rules(sample), [], sample)

    def test_a_key_shaped_string(self):
        body = "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"
        for sample in ("sk" + "-" + body, "sk" + "-proj-" + body, "sbmcp" + "_" + body, "ghp" + "_" + body,
                       "github" + "_pat_" + body, "-----BEGIN OPENSSH " + "PRIVATE KEY-----"):
            self.assertEqual(self.rules(sample), ["key"], sample[:6])

    def test_a_key_is_not_printed_whole(self):
        body = "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"
        (_line, _rule, shown), = check_public.check_text("docs/sample.md", "sk" + "-" + body)
        self.assertNotIn(body, shown)

    def test_the_made_up_tokens_of_the_tests_pass(self):
        for token in check_public.KNOWN_FAKE_KEYS:
            self.assertEqual(self.rules(f'token = "{token}"'), [], token)

    def test_a_short_prefix_is_not_a_key(self):
        self.assertEqual(self.rules("the key starts with sk- and the token with sbmcp_…"), [])

    def test_a_vendor_and_words_about_selling(self):
        for sample in ("deployed on Fly" + ".io", "the monet" + "isation plan", "a commer" + "cial service"):
            self.assertEqual(self.rules(sample), ["word"], sample)

    def test_the_rule_in_vision_passes_and_only_there(self):
        rule = "- " + check_public.VISION_RULE + ": no price, no account here"
        self.assertEqual(self.rules(rule, "VISION.md"), [])
        self.assertEqual(self.rules(rule, "README.md"), ["word"])
        self.assertEqual(self.rules("another commer" + "cial line", "VISION.md"), ["word"])

    def test_french_speech_between_guillemets(self):
        for said in ("oui, c'est bon", "on lui a pas donné de clé", "puis on le joint", "il faut y penser",
                     "j'ai lancé\nun brain"):
            self.assertEqual(self.rules("Owner: « " + said + " »"), ["speech"], said)

    def test_names_of_the_interface_and_the_products_own_french_pass(self):
        for shown in ("busy", "Garden compost", "created by you (owner)", "Resources › Articles",
                      *check_public.PRODUCT_FRENCH):
            self.assertEqual(self.rules("the screen says « " + shown + " »"), [], shown)

    def test_a_finding_names_its_file_and_line(self):
        (line, rule, _shown), = check_public.check_text("docs/sample.md", "one\ntwo\n" + "/mnt" + "/c/x\n")
        self.assertEqual((line, rule), (3, "machine"))


FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.S | re.M)
INLINE_CODE = re.compile(r"`[^`\n]*`")
MD_LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_LINK = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""", re.I)
OUTSIDE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.I)


def links_of(path: str, text: str) -> list[str]:
    """The targets of the links and pictures of one document, as written."""
    if path.endswith(".md"):
        text = INLINE_CODE.sub("", FENCE.sub("", text))
        return MD_LINK.findall(text) + HTML_LINK.findall(text)
    return HTML_LINK.findall(text)


def broken_links(path: str, text: str, tracked: set[str]) -> list[str]:
    folders = {posixpath.dirname(name) for name in tracked}
    broken = []
    for target in links_of(path, text):
        if OUTSIDE.match(target):
            continue  # the web, a mail address, or a place in the same page
        file = target.split("#", 1)[0].split("?", 1)[0]
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), file))
        if resolved not in tracked and not (file.endswith("/") and resolved in folders):
            broken.append(f"{path}: {target}")
    return broken


@unittest.skipUnless(TRACKED, "needs git and a checkout: a link must lead to a tracked file")
class Links(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tracked = set(check_public.tracked_files())
        cls.documents = sorted(name for name in cls.tracked if name == "index.html" or (
            name.endswith(".md") and (posixpath.dirname(name) in ("", "docs"))))

    def test_the_documents_are_the_ones_expected(self):
        for name in ("README.md", "docs/README.md", "STATUS.md", "CONTRIBUTING.md"):
            self.assertIn(name, self.documents)

    def test_every_relative_link_and_picture_leads_to_a_tracked_file(self):
        broken = []
        for name in self.documents:
            broken += broken_links(name, (REPO / name).read_text(encoding="utf-8"), self.tracked)
        self.assertEqual(broken, [], "links that lead nowhere:\n" + "\n".join(broken))

    def test_the_readme_links_what_a_first_visit_needs(self):
        targets = set(links_of("README.md", (REPO / "README.md").read_text(encoding="utf-8")))
        for needed in ("index.html", "devlog/index.html", "docs/README.md", "STATUS.md", "SECURITY.md",
                       "CONTRIBUTING.md", "LICENSE"):
            self.assertIn(needed, targets)

    def test_the_documents_folder_lists_each_of_its_documents(self):
        listed = set(links_of("docs/README.md", (REPO / "docs" / "README.md").read_text(encoding="utf-8")))
        for name in self.tracked:
            if name.startswith("docs/") and name != "docs/README.md":
                self.assertIn(posixpath.basename(name), listed, f"docs/README.md does not list {name}")


class LinkRules(unittest.TestCase):
    TRACKED = {"README.md", "docs/a.md", "devlog/index.html", "devlog/img/x.png"}

    def test_a_link_that_leads_nowhere_is_found(self):
        text = "see [this](docs/missing.md) and ![pic](devlog/img/none.png)"
        self.assertEqual(broken_links("README.md", text, self.TRACKED),
                         ["README.md: docs/missing.md", "README.md: devlog/img/none.png"])

    def test_links_that_lead_somewhere_pass(self):
        text = ("[a](docs/a.md#part) ![pic](devlog/img/x.png) [web](https://example.org/x) [top](#top) "
                "[folder](devlog/) <a href='devlog/index.html'>d</a>")
        self.assertEqual(broken_links("README.md", text, self.TRACKED), [])

    def test_a_link_is_resolved_from_its_document(self):
        self.assertEqual(broken_links("docs/a.md", "[up](../README.md) [x](../devlog/img/x.png)", self.TRACKED), [])
        self.assertEqual(broken_links("docs/a.md", "[up](README.md)", self.TRACKED), ["docs/a.md: README.md"])

    def test_code_is_not_read_as_links(self):
        text = "```json\n{\"a\": \"[x](nowhere.md)\"}\n```\nand `[y](nowhere.md)`"
        self.assertEqual(broken_links("README.md", text, self.TRACKED), [])

    def test_a_page_of_html(self):
        text = '<a href="devlog/index.html">d</a> <img src="devlog/img/none.png" alt=""> <a href="mailto:x@y.z">m</a>'
        self.assertEqual(broken_links("index.html", text, {"devlog/index.html"}), ["index.html: devlog/img/none.png"])


if __name__ == "__main__":
    unittest.main()
