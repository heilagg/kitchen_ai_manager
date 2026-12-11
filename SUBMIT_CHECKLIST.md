# Submission checklist (Relate by Neo4j hackathon)

Deadline: **December 11, 2026, 18:00 PST** (= December 12, 07:00 in Almaty, UTC+5).

## Already done

- [x] Public repository: https://github.com/heilagg/kitchen_ai_manager
- [x] Topics `relate` and `relate-neo4j-hackathon` added with `gh repo edit` (plus `neo4j`, `knowledge-graph`)
- [x] Relate store committed in single-file mode: `backend/data/kitchen.rl`
- [x] README explains how and why Relate is used, the single-file mode, quick start, and how to explore the store
- [x] `make demo` checked on a clean clone
- [x] Tests pass (`make test`), `npm run build` passes
- [x] Devpost text: `DEVPOST.md`; video script: `VIDEO_SCRIPT.md`

## You do by hand

1. [ ] **Branch for judges.** Work is on `relate-hackathon`. If it is merged into `main` before you submit, link `main`. If not, link https://github.com/heilagg/kitchen_ai_manager/tree/relate-hackathon in Devpost (the README says the same).
2. [ ] **Screenshot (optional).** `docs/screenshot.png` is an 800 px capture of the pesto fix. For a sharper one, take a full-window screenshot of the same screen, save it over `docs/screenshot.png`, commit and push.
3. [ ] **Check the repo is public** (Settings -> General -> Danger zone shows "Change visibility: make private").
4. [ ] **Record the video** (1-2 minutes) with `VIDEO_SCRIPT.md`. Upload to YouTube (unlisted is fine) or Vimeo.
5. [ ] **Fill in Devpost:** project name "FridgeGraph", tagline, text from `DEVPOST.md`, "Built with" tags, repository link, video link, screenshot.
6. [ ] In the Devpost form, answer how Relate is used: "embedded in the Django process, single-file mode, store committed at backend/data/kitchen.rl".
7. [ ] **Submit before the deadline**, then open the public project page and check the video plays and the links work.

## If something breaks

- "storage locked": another process has the store open. Stop the server, then run the command again.
- "The kitchen graph store was not found": `cd backend && .venv/bin/python manage.py seed_graph`.
- Demo dates look old: run `make demo` again (it resets the demo user, dates are relative to today).
