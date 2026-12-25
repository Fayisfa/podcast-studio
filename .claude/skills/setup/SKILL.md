---
name: setup
description: Install or repair Podcast Studio on this computer. Use when the user types /setup, has just cloned the project, or something is missing.
disable-model-invocation: true
---
1. Run `./bin/studio doctor` (if it says to run setup first, everything is missing).
2. Tell the user what will be installed: ffmpeg, whisper-cpp, node and uv through Homebrew if missing; a 1.6 GB speech model from Hugging Face; a small face model from OpenCV; and the public skills ghost-editor and clipify from GitHub at pinned versions, plus the HyperFrames drawing guides that `/animate` reads. Ask before starting.
   After an update (`git pull`), or if a command says a package is missing, `./setup.sh --no-models` is enough.
3. Run `./setup.sh` in the background (add `--translate`, 3.1 GB more, only if their episodes are not in English).
4. Offer to set up their branding with the `brand` skill: show name, logo, colours, names and technical terms.
5. Report the doctor result in plain words, then suggest: put an episode in `originals/` and type `/moments <file>`.
