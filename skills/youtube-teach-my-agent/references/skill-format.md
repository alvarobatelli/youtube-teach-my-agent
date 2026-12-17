# Format of the generated skill

Read this in step 5 of the workflow, and again when you merge in an update.

## Structure

```
<name>/SKILL.md            frontmatter name and description, at most 300 lines
<name>/topics/<topic>.md   one file per topic, at most 400 lines each
<name>/disagreements.md    where sources disagree
<name>/gaps.md             what the sources do not cover
<name>/house-rules.md      the user's own rules, never edited by updates
<name>/sources.md          credits: every channel and video, with links
<name>/manifest.json       machine-readable state
<name>/CHANGELOG.md        one entry per version
```

These are the only files a generated skill may hold. `ytma verify` reports any other file as an error, and `ytma install` copies nothing else. Replace every `{{placeholder}}` of the templates: `verify` reports a leftover `{{` as an error.

Start from the files in `templates/`. File names stay in English. Everything written for people (headings, field labels, rules, the description) is in the user's language, and `language` in the manifest says which. It is a BCP 47 code such as `en`, `pt-BR` or `es`. Translate the English labels of the templates.

The working copy lives in `<data folder>/skills/<name>/`. Installing copies it to an agent's skills folder. Always edit the working copy, never the installed one.

## SKILL.md of the generated skill

- `name`: the skill name, lowercase letters, digits and hyphens (at most 64), the same as the folder name and as `name` in `manifest.json`.
- `description`: what the skill knows and when to load it. Put the whole value in double quotes: an unquoted colon followed by a space makes the frontmatter invalid YAML, and `verify` reports it. Name the subject and 4 to 8 concrete situations or phrases that should load it. Also say what it is not for, if neighbors exist. Write it in the user's language, plus a few English terms if users may ask in English.
- Body: how to use the skill (read the topic that matches the task), the priority order, how to read a rule, how to cite, what to do when the sources do not cover the question, and a topic index with one line per topic. Keep it short. Detail lives in the topic files.

## Topic files

Split by what the user will ask, not by video. Typical size is 8 to 25 rules per topic. Start each file with a one-paragraph summary and keep rules in a stable order (most used first). If a file goes past 400 lines, split it.

## A rule

A rule is a `### <title>` section. The program only depends on the `###` headings and on the citation tags, but keep every field:

```
### Short title of the rule
- When: the situation where it applies
- Do: the action, in one or two sentences
- Why: the reason the creator gives
- Strength: 3 videos, 2 creators
- Sources: [yt:XXXXXXXXXXX@12:40] "short quote" ; [yt:YYYYYYYYYYY@3:05]
- Date: 2026-03-14
- Marks: divergence | to review | on-screen only   (optional, any of them)
```

- **Strength** counts distinct videos and distinct creators (channels) that support the rule. A rule from one video is "1 video, 1 creator". More creators means stronger.
- **Sources** lists every supporting tag. At least the first tag has a quote of at most 25 words, in the video's original language. Do not quote the same creator at length.
- **Date** is the upload date of the newest supporting video.
- A citation tag is `[yt:<11 characters>@<m:ss>]` or `@<h:mm:ss>` for videos over an hour. The link for a tag is `https://youtu.be/<id>?t=<seconds>`.

Marks:
- **divergence:** another source says something different. The rule links to `disagreements.md`.
- **to review:** the rule depends on something that changes (platform policy, price, menu, law) and the newest source is old (12 months or more), or an official change is likely. The skill tells the agent to check the official source before relying on it.
- **on-screen only:** the speaker relies on what is on screen, and the transcript does not carry the detail. The skill tells the agent not to invent the exact value.

## Merging notes into rules

1. List the rules of all notes, grouped by topic.
2. The same advice in different words is one rule. Merge it: combine the tags, count videos and creators, keep the newest date, keep the clearest wording.
3. If sources give different advice for the same situation, do not choose. Keep one rule per position, mark both "divergence", and add an entry to `disagreements.md`: the situation, each position, who said it (creator, video, date, tag), and, when it is visible, a likely reason (different date, different market, different budget). Tell the reader that the skill does not decide.
4. Advice that depends on context ("it depends on the size of the account") becomes a rule with the condition in When.
5. Put things the user asked for and no source covers in `gaps.md`. Add gaps you noticed: topics the scope needs where fewer than 2 sources speak.
6. Drop what is only opinion without an action, and what is outside the scope.
7. Never write a rule that has no tag, and never put a tag that is not from a fetched video.

## Disagreements and gaps

`disagreements.md`: one `##` section per disagreement, with the situation and each position as a list item. `gaps.md`: one list item per gap, with the reason (no source, one source, only outdated sources).

## Priority

The generated skill teaches the agent this order, from highest to lowest:

1. Official rules: law, the platform's own policy or documentation, contracts.
2. `house-rules.md`: the user's own rules.
3. What the videos teach.

If a video rule conflicts with an official rule or with a house rule, the higher one wins, and the agent says so. Updates never change `house-rules.md`.

## sources.md

Credits for every channel and video used: channel name, video title, upload date, and link. The last line is the removable line "Made with youtube-teach-my-agent". Do not include transcripts.

## manifest.json

Fields: `schema` (1), `name`, `version` (start at 1.0.0), `language`, `scope` (`include` and `exclude` lists), `sources`, `videos`, `made_with`. Keep only the source types the skill uses.

- `sources`: `{"type": "video", "id": ...}`, `{"type": "channel", "url", "channel_id", "filters"}`, `{"type": "playlist", "url", "playlist_id", "filters"}`, or `{"type": "theme", "query", "lang", "filters"}`. The `filters` object holds `match`, `since`, `min_minutes`, `max_minutes`. To remove a source, add `"removed": true` to it and leave it where it is: never delete or reorder sources, because `videos[...].source` is an index into this list.
- `videos`: each video id maps to `{"status": "used" or "rejected", "source": <index in sources>, "added": "YYYY-MM-DD"}`. Everything you fetched and used is `used`. Videos offered and declined are `rejected`.
- Fill in real values only. The file must be valid JSON.

## Size and style

- Plain, short sentences. Specific over general.
- No transcript text beyond quotes of 25 words.
- Write rules in the imperative when they are advice.
- Say "the creator says" when the claim is an opinion.
