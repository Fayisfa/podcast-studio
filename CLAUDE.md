# Podcast Studio
Turns podcast episodes into vertical reels. The user is not a video engineer: use plain words.

- `/setup`, `/moments`, `/reel`, `/brand` are the commands. All work goes through `./bin/studio`.
- `originals/` is never changed. `work/` can be rebuilt. `reels/<episode>/<name>/reel.yaml` is the source of truth for a reel.
- Always preview, wait for the user's approval, then render the final. Never publish anything.
- Preserve the speaker's meaning. Only use media the user has the right to publish, and record its source.
- Ask before downloads and before sending footage or audio to any online service. `ghost-editor` has steps that send frames to Google Gemini: do not use those without a clear yes.
- Code is in `studio/`; run `.venv/bin/python -m unittest discover tests` after changing it.
- Plans: `docs/ROADMAP.md` (next versions), `docs/APP-PLAN.md` (on hold; don't build it unless asked).
