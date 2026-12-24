---
name: brand
description: Set or change the show's look (logo, colours, fonts, caption style, end card, names and terms). Use when the user types /brand or asks to change how all reels look.
---
Request: $ARGUMENTS

Edit `brand/brand.yaml` (if it is missing, copy it from `brand/starter/`, which stays as it is); logos go in `brand/`, fonts in `brand/fonts/`. Show the current settings, change only what was asked, and keep enough contrast between `light` text and `dark` cards. The `panel:` section controls the panel style: background colour, optional header picture (1080x400), logo animation and headline colours. If the episodes already have a logo in the picture, set `video_logo:` (its left, top, right and bottom in % of the picture; look at a few frames to measure) so crops don't slice it. If speech is heard as the wrong language, set `language:`; episodes are then read again. Ask for a logo or font file rather than making one up, and check that a font's licence allows this use. Git ignores the user's branding, so it is never published; remind them to back it up. This changes every reel made from now on, so offer a preview of one existing reel to see it.
