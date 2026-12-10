---
name: update-project-bible
description: Refresh docs/PROJECT-BIBLE.md so it matches the current code, config, docs and branches of MOD-SA. Use when the user asks to update, refresh, sync or re-verify the project bible, or after a merge to dev or main that changes the backend, frontend, nginx, compose, data or docs.
---

# Update the MOD-SA Project Bible

Goal: make `docs/PROJECT-BIBLE.md` true for the current `origin/dev`, changing only what drifted. Documentation only: never edit code, config, tests, Docker or nginx files.

## Truth rules (same as the original bible)

- Every statement comes from code, config or docs you read in this run. Cite the file path (and function or section) beside non-obvious facts.
- Label inferred facts **INFERRED**; label what cannot be determined **UNKNOWN** or **TODO(owner)**. Never guess hostnames, ports, limits, thresholds, retention periods or credentials.
- Copy a fact that `docs/auth-design.md` marks VERIFIED only with that label and its date.
- When two sources disagree, report it in section 11.3 and say which one the code supports.
- No secrets: env var names and purposes only, never values, never anything from a real `.env`. No real student data.
- Do not fix bugs or doc conflicts you find. List them in section 11.

## Procedure

1. **Branch.** `git fetch origin '+refs/heads/*:refs/remotes/origin/*'`. Work on a new branch from `origin/dev` (for example `docs/bible-<yyyy-mm-dd>`). Never work on `dev`, `main`, `improve-chatbot` or `graph-rag` directly. Never push, merge or open a PR unless the user says so. If the checkout is shared with another session, `git add` only your own paths.
2. **Find what changed.** Read the bible's header and section 15 for the last verified commit. Run `git diff --stat <old>..origin/dev` and `git log --oneline <old>..origin/dev`. If the old commit is unknown or not an ancestor, re-verify everything.
3. **Re-read the sources for every section the diff touches** (table below). Read the files; do not rely on the old bible text.
4. **Re-measure counts** that the bible states. Do not copy old numbers.
   - Chunk files, chunks per category and total: count `data/chunks/**/*.json` and each file's `chunks` length.
   - Test counts: run the tests (step 6).
   - Branch relations: `git rev-list --count origin/dev..origin/<branch>` and the reverse, for `main`, `improve-chatbot`, `graph-rag`; also `git log --oneline origin/dev..origin/<branch>` and `git merge-base`.
5. **Re-check unmerged branches.** Diff `origin/improve-chatbot` and `origin/graph-rag` against their merge bases. Update section 4.6 and section 9. If a branch merged into `dev`, move its facts into the normal sections (4.5, 5, 6) and remove the "only on branch" labels. Check that `docs/retrieval-relevance-threshold.md` is on `dev` before linking it as a `dev` file.
6. **Run the checks you can run without secrets and record the real results** in section 13 (date, commit, outcome):
   - Backend, from `backend/`: `python -c "import main"` and `python -m unittest discover -s tests -p "test_*.py" -v`. The first LangChain import can take several minutes; run it in the background with output to a file, and read the `Ran N tests` line.
   - Frontend: `cd frontend && npm ci && npm run check`. If `npm ci` fails with `EPERM` because `node_modules` is locked, copy the tracked frontend files to a scratch folder and run it there. Do not kill the user's processes.
   - Do not run Docker or call the gateway or touch the live VM. Say so in section 13.
7. **Edit the bible in place.** Keep section order and numbering (1 to 15). Change only drifted facts. Keep the first sentence of each section as its main point. Keep style: plain short sentences, tables for lookups, one Mermaid diagram, no emoji, English with Thai terms kept in Thai.
8. **Update the bookkeeping.**
   - Line 3 (the commit the file describes), section 13 intro, section 9 "State on <date>", section 15 "Last verified" (date and full `origin/dev` hash).
   - Section 10 decisions log: add new decisions with date and source file; never delete old ones.
   - Section 11: close items that are done (say how you know), add new ones, re-check every conflict row in 11.3 against the current files and drop rows that no longer hold.
   - Section 15: add any new file in `docs/` (run `git ls-files docs`), remove deleted ones.
9. **Self-check before committing.**
   - `grep -n -i -E "api[_-]?key *[:=]|secret *[:=]|token *[:=]|password *[:=]" docs/PROJECT-BIBLE.md` shows only variable names, no values.
   - Every path you cite exists: extract backticked paths and `test -e` them (skip ones marked "only on branch").
   - Every section 1 to 15 heading is still present and in order.
   - Spot-check five numbers (limits, counts, timeouts) against their source files.
10. **Commit** with Conventional Commits, small and focused: `docs: refresh project bible to <short-hash>`. Include the repo's required attribution line. Use a separate commit for any pointer change in `CLAUDE.md` or `AGENTS.md`.
11. **Report** to the user: the file changed, what drifted (short list), conflicts between sources (new and resolved), every UNKNOWN or TODO(owner), and which facts you could not verify. Ask instead of guessing.

## Where each section's facts come from

| Bible section | Re-read these |
|---|---|
| 1 Purpose | `README.md`, `backend/prompts/rag_prompt.py`, `backend/services/rag_service.py` (fallback text), `backend/schemas/chat.py` |
| 2 At a glance | `docker-compose*.yml`, `nginx/Dockerfile`, `backend/Dockerfile`, `README.md`, `DEPLOYMENT.md` |
| 3 Repository map | `git ls-files` top level, `CLAUDE.md`, `.gitignore` |
| 4 Backend | `backend/main.py`, `config.py`, `api/`, `services/`, `core/`, `pipeline/`, `schemas/`, `prompts/`, `requirements.txt`, `.env.example`, `.env.vm.example` |
| 5 API contract | `nginx/nginx.conf` (locations, limits, error pages), `backend/api/`, `backend/main.py` (CORS), `frontend/src/services/api.ts`, `backend/tests/` |
| 6 Frontend | `frontend/package.json`, `vite.config.ts`, `src/` (routes, hooks, services, utils, i18n, theme), `frontend/README.md`, `frontend/.env.example` |
| 7 Data | `data/` layout, `data/pipeline/README.md`, `data/evaluation/README.md`, `scripts/backup.sh`, `restore.sh`, `reindex.sh`, `backend/services/ingestion_service.py`, `pipeline/manifest.py` |
| 8 Deployment | `DEPLOYMENT.md`, `docker-compose*.yml`, `render.yml`, `run.bat`, `docs/MIGRATION-TODO.md` |
| 9 Branches | `git` history and branch relations (step 4), `AGENTS.md` commit rules, `docs/auth-design.md` |
| 10 Decisions | `docs/auth-design.md`, `CLAUDE.md`, `docs/MIGRATION-TODO.md`, any new decision doc in `docs/` |
| 11 Open work | `docs/auth-design.md`, `docs/MIGRATION-TODO.md`, `TODO(owner)` search: `grep -rn "TODO(owner)" . --include=* --exclude-dir=node_modules --exclude-dir=.git` |
| 12 Conventions | `CLAUDE.md`, `AGENTS.md`, `docs/auth-design.md` section 7 |
| 13 How to run | commands from step 6, with fresh results |
| 14 Glossary | terms in `data/chunks` titles and category names, prompts, UI strings; add only terms found in the repo |
| 15 Document index | `git ls-files docs`, plus root and component READMEs |

## Pitfalls seen before

- `CLAUDE.md` and `AGENTS.md` may lag the code (for example they said there were no tests). Trust the code and the tests you ran.
- `RETRIEVAL_MIN_RELEVANCE` exists in config and env examples; check whether any code reads it before claiming a relevance gate exists on `dev`.
- Older docs mention `backend_new/`, Render, Vercel and ngrok. Production is the on-prem Nginx stack; report stale docs, do not copy them.
- Windows consoles garble Thai: print with `PYTHONIOENCODING=utf-8` to a file and read the file.
- `git config core.quotepath off` makes Thai file names readable in `git ls-files`.
- Do not stage unrelated working-tree changes from another session.
