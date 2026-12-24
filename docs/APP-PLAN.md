# The app (on hold)

The Claude Code version comes first. This is a sketch for later.

**Start it when** someone without Claude Code needs to make reels, or chatting is clearly slower than dragging things on a timeline.

## What it would be
A page in the browser, running on your own computer: transcript on the left, video in the middle, chat on the right, simple timeline below. Select words, ask for an edit, see it, adjust it, undo it.

## What it reuses
`studio/` already does the work, and `reel.yaml` is the saved project. The app would read and write the same file, so reels made in either place open in both.

## Steps
1. Local page: open an episode, read the transcript, make and preview a reel with buttons.
2. Direct editing: drag start and end, move graphics, fix captions, version history.
3. Chat inside the page, through the Claude API. This is billed separately from a Claude subscription.
4. Only if a team needs it: accounts, shared projects, cloud storage and rendering.

## Decide before starting
- Who uses it, and on which computers
- HyperFrames (what we use now, Apache-2.0) or Remotion (free for teams up to 3 people; check its current terms)
- Monthly budget for AI use, storage and rendering

## Left out
AI-generated video of real people, automatic posting, and support for several AI providers until there is a reason.
