---
name: "{{skill_name}}"
description: "{{One or two sentences: what this skill knows about the subject. Then 4 to 8 concrete situations or phrases that should load it. Then what it is not for.}}"
---

# {{Skill title}}

{{One paragraph: what the subject is, who the skill helps, and that the knowledge comes from the videos credited in sources.md.}}

## How to use this skill

1. Read the topic file that matches the task. Open only the topics you need.
2. Apply the rules whose "When" matches the situation. Check "Strength" and "Marks" before relying on a rule.
3. If the task is not covered by any rule, say that the sources do not cover it. Do not invent an answer. Look at `gaps.md`.
4. When you rely on a rule, cite its tag so the user can check the video.

## Priority

When rules conflict, the higher level wins:

1. Official rules: law, the platform's own policy or documentation, contracts.
2. `house-rules.md`: the user's own rules.
3. What the videos teach (the topic files).

Say which level decided, when it matters.

## How to read a rule

Each rule is a `###` section with these fields:

- When: the situation where it applies.
- Do: the action.
- Why: the reason the creator gives.
- Strength: how many videos and creators support it. More creators means more weight.
- Sources: tags like `[yt:VIDEOID@12:40]` with a short quote. A tag opens at `https://youtu.be/VIDEOID?t=760` (the number is the time in seconds).
- Date: the upload date of the newest supporting video.
- Marks (optional):
  - divergence: another source disagrees. Read `disagreements.md`. Do not pick a side for the user. Show both.
  - to review: this may be out of date. Check the official source before relying on it.
  - on-screen only: the speaker relies on what is shown on screen. Do not state exact values you cannot see in the rule.

## Topics

| Topic | File | What it covers |
|---|---|---|
| {{Topic name}} | `topics/{{topic}}.md` | {{one line}} |

## Other files

- `disagreements.md`: where the sources disagree.
- `gaps.md`: what the sources do not cover.
- `house-rules.md`: the user's own rules. They come before the videos.
- `sources.md`: credits for every channel and video.
- `CHANGELOG.md`: version history.

## Limits

- The rules come from the videos listed in `sources.md`, as of the dates shown. They are not official documentation.
- Quotes are short on purpose. The full transcripts are not part of this skill.
- Version {{version}}, built {{date}}.
