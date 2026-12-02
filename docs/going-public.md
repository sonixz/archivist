# Going public: the text and the checklist

> **Done on 2026-12-01.** The repository was opened by these steps, the same day. The page is
> kept as a record of how; the boxes below were not ticked one by one.

For the owner. Loop 006 (2026-12-01) made the repository ready to be read by a stranger; it did
not open it. This page holds what is typed on GitHub that day, and the steps, in order. Nothing
here was done: each step is an act of the owner.

## The description

Proposed, 98 characters:

> A local knowledge store for coding agents: they propose over MCP, an archivist files, you approve.

## The topics

Proposed, eight:

`mcp` · `model-context-protocol` · `knowledge-base` · `second-brain` · `coding-agents` ·
`self-hosted` · `sqlite` · `tui`

## Before the day

- [x] **Confirm the licence.** MIT, confirmed by the owner on 2026-12-01.
- [ ] **Confirm the copyright line.** `LICENSE` says « Copyright (c) 2026 sonixz », and
      `THIRD_PARTY_NOTICES.md` repeats it for the source. If another holder's name is wanted,
      change both.
- [ ] **Accept or correct what Loop 006 wrote**: the README, [SECURITY.md](../SECURITY.md),
      [CONTRIBUTING.md](../CONTRIBUTING.md), the front page `index.html`.

## The day: a new history

The present repository keeps its history and **stays private**. The public repository starts
from **one commit**: the files as they are, with no past. The past holds what was cleaned (the
owner's quoted words, paths of the build machine, private references): cleaning the files does
not clean the history, so the history is not published.

Do **not** change the visibility of the present repository: that would publish its history.

1. In the present clone, on an up-to-date `main` with nothing uncommitted, run the checks:

   ```bash
   git status --short                       # must print nothing
   uv run python tools/check_public.py      # must say: Nothing found
   uv run python -m unittest tests.python.test_public -v
   ```

2. Rename the present repository on GitHub, so that its name is free: for example
   `sonixz/archivist` becomes `sonixz/archivist-private`. It stays private. Update the remote of
   the clone (`git remote set-url origin …`).

3. Create a **new, empty** repository on GitHub under the public name (`sonixz/archivist`), with
   no README, no licence and no `.gitignore` added by GitHub. Leave it **private** for now.

4. Make the one commit on an orphan branch, which has no parent, and push that branch alone to
   the new repository:

   ```bash
   git checkout --orphan public-main
   git add -A
   git status --short | head                # every tracked file, as new; nothing ignored
   git commit -m "Archivist: a knowledge store with an archivist, served over MCP"
   git log --oneline | wc -l                # must print 1
   git remote add public https://github.com/sonixz/archivist.git
   git push public public-main:main
   git checkout main                        # back to the private history
   ```

   `git add -A` on an orphan branch stages the working tree: the tracked files, and any
   untracked file that `.gitignore` does not cover. Step 1 made sure there is none.

5. Check what was pushed, from a fresh clone of the **new** repository:

   ```bash
   git clone https://github.com/sonixz/archivist.git /tmp/archivist-public-check
   cd /tmp/archivist-public-check
   git log --oneline | wc -l                # 1
   git log -1 --format='%an <%ae>'          # the name and address the world will see
   uv sync --locked && uv run python tools/check_public.py
   ```

   The author's address of that commit is public for good: use the no-reply address GitHub
   gives (`git config user.email` before step 4).

6. From then on, work happens in the public repository. Keep the private one as an archive: do
   not add it as a remote of a public clone, and never push one history into the other (git
   would refuse, the two share no commit; do not force it).

## The day: settings of the public repository

- [ ] **Description and topics**: the texts above (the gear next to « About »). The website
      field is the site's address, if one is enabled below.
- [ ] **Private vulnerability reporting**: Settings → Security (« Advanced Security » or « Code
      security ») → « Private vulnerability reporting » → Enable. [SECURITY.md](../SECURITY.md)
      sends people there: check that the « Report a vulnerability » button shows in the
      « Security » tab.
- [ ] **The static site, if wanted**: Settings → Pages → Source « Deploy from a branch », branch
      `main`, folder `/ (root)`. The front page is `index.html` at the root and the devlog is
      under `devlog/`. The file `.nojekyll` at the root tells GitHub to serve the files as they
      are, with no build. Then open the address it gives, the front page and one devlog page, on
      a phone too.
- [ ] **Make it public**: Settings → General → « Change repository visibility ». Only now, and
      only the new repository.
- [ ] **Read the first CI run** (the « Actions » tab): the tests on Python 3.12 and 3.13. The
      history of runs starts again with the new repository.
- [ ] **Look at the open dependency updates**: Dependabot opens its pull requests again on the
      new repository (`.github/dependabot.yml`: packages and actions, weekly). Those opened on
      the private one were not looked at; they do not follow.
- [ ] **Issues**: leave them on; [CONTRIBUTING.md](../CONTRIBUTING.md) asks for an issue before
      a large change.

## The day: the tag and the release

Once the repository is public and its first CI run is green. The panel and the package already
say 0.1.0 (`archivist.VERSION`): the tag says the same.

```bash
cd /tmp/archivist-public-check            # the fresh clone of the public repository (step 5)
git tag -a v0.1.0 -m "Archivist 0.1.0: the first public version, local only"
git push origin v0.1.0
gh release create v0.1.0 --repo sonixz/archivist --prerelease \
  --title "Archivist 0.1.0" --notes-file docs/release-v0.1.0.md
```

- [ ] The notes are [release-v0.1.0.md](release-v0.1.0.md): `--notes-file` takes the whole file;
      remove its first lines (down to the rule `---`) on GitHub, or paste the rest by hand.
- [ ] It is a **pre-release** on purpose: local only, tried on one system.
- [ ] No package on an index: not in this release.

## After

- [ ] STATUS.md says the repository is private: change that line, and the sentence of the README
      about reading the HTML pages once a site exists.
- [ ] The links of the front page to the repository (`https://github.com/sonixz/archivist`) lead
      somewhere only once the repository is public: click each.

## What this page does not cover

A logo, a domain name, a package on an index, releases and version tags: out of the scope of
Loop 006.
