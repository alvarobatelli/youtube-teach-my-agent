# youtube-teach-my-agent

![youtube-teach-my-agent: your agent learns from YouTube, and keeps learning](assets/cover.jpg)

[Português (Brasil)](README.pt-BR.md)

[![listed on skills.pub](https://skills.pub/api/claim/badge?repo=alvarobatelli%2Fyoutube-teach-my-agent)](https://skills.pub/repo/alvarobatelli/youtube-teach-my-agent)

**Teach your AI agent a subject from YouTube videos, with a source for every rule, and keep it up to date.**

You give your agent videos, a channel, a playlist or just a theme. It reads the captions and writes a skill: short rules, each one tied to the video and the minute it came from. When new videos appear, it tells you and updates the skill after you approve.

An illustration of one rule in a generated skill (invented topic, not a real video):

```markdown
### Feed the starter at the same hour every day

- **When:** you keep a sourdough starter at room temperature.
- **Do:** feed it at the same hour every day, with equal weights of flour and water.
- **Why:** a steady schedule keeps the yeast active and the smell predictable.
- **Strength:** 2 videos, 2 creators.
- **Sources:** [yt:aBcDeFgHiJk@4:12] "same hour every day, so the starter knows when to wake up"
  and [yt:kJiHgFeDcBa@1:03:40] "weigh it, do not guess with cups"
- **Date:** 2026-11-02
```

The tag `[yt:<id>@m:ss]` is the proof. It points to a video and a minute, and the optional quote is copied from the transcript. You can open `https://youtu.be/<id>?t=<seconds>` and check it. The `ytma verify` command checks every tag against the transcripts in your library: the video must be there and the minute must exist. A quote that matches the transcript exactly passes. A close match (a word or two differs) is flagged, so the agent reviews it. A quote that is not found near that minute fails. Then the agent judges a random sample of quotes, to see whether each one really supports its rule.

## Install

In Claude Code, one line at a time:

```
/plugin marketplace add alvarobatelli/youtube-teach-my-agent
/plugin install youtube-teach-my-agent@youtube-teach-my-agent
```

With the skills CLI (other agents):

```
npx skills add alvarobatelli/youtube-teach-my-agent
```

Restart your agent after installing.

## Requirements

- Python 3.11 or newer.
- [uv](https://docs.astral.sh/uv/) is recommended. It installs the one dependency (`yt-dlp`) by itself when the tool runs. Without uv, run `python -m pip install -U "yt-dlp>=2026.12.12"` and use `python` where this README says `uv run`.
- Optional, only for videos that have no captions: `ffmpeg` on your PATH, plus `onnx-asr` (run through `uv run --with "onnx-asr[cpu,hub]>=0.13"`). See "Videos without captions" below.

Ask your agent to run `setup-check`. It lists what is missing and how to fix it.

## First use

Just ask your agent. Pick the way that fits you.

**1. Your own list of videos.** The list is final. The tool does not search, does not filter and does not ask you to approve it. It only checks that each link works.

> Teach yourself sourdough baking from these videos and make a skill called `sourdough`: https://www.youtube.com/watch?v=... https://www.youtube.com/watch?v=...

**2. A channel or a playlist.** The agent lists the videos, picks the ones that fit your theme, and shows you the list to approve.

> Make a skill about home espresso from this channel: https://www.youtube.com/@... Only videos about grinders and dialing in.

**3. Just a theme.** The agent searches YouTube, picks videos, and shows you the list to approve.

> Teach yourself how to repot houseplants, in English, using the best recent videos you can find.

In modes 2 and 3 you see a table before anything is downloaded: number, title, channel, date, length, why it was chosen, plus the total number of videos, hours and an estimate of tokens.

## How it works

1. **Candidates.** The agent finds videos from your list, your channel or playlist, or a search.
2. **Approval.** For channels, playlists and themes you approve the list. Nothing is downloaded before that.
3. **Captions.** `ytma fetch` saves each transcript in a library on your computer. It uses the captions in the video's own language, never a translated track.
4. **Notes.** The agent writes one note per video: the rules, what the video covers, what it ignored (ads, selling a course) and what is only shown on screen.
5. **Skill.** The agent merges the notes into a skill with short topic files, a sources file with credits, and a manifest. `ytma verify` checks it. You see any warning before it is installed. Then the agent tests it on questions from your theme and on a question the sources do not cover, where the right answer is "the sources do not cover this".

## Large lists

Before it downloads anything, the agent runs `ytma estimate` on your final list, even when the list is your own, and tells you the number of videos, hours, an estimate of tokens and the number of waves. A wave is 20 videos. After wave 1 you already have an installed skill; each next wave is added like an update, with a snapshot first, and you can stop between waves. A video that already has a note is never done twice, so you can resume later.

## Keeping it current

`ytma new <skill>` (or `ytma new --all`) lists videos you have not used yet, from the channels, playlists and themes behind each skill. It uses no AI, costs nothing and does not write any file. Your own list of videos never grows by itself.

If you want a regular check, schedule that one command. First ask your agent to run `setup-check` once. It copies the tool to a stable place, `~/.youtube-teach-my-agent/bin/ytma.py` (inside your data folder), and prints that path as `runner`. Schedule that copy, not the skill folder, so the schedule keeps working when the skill is updated or moved. Running `setup-check` again refreshes the copy. If you changed `YTMA_HOME`, use that folder instead of `~/.youtube-teach-my-agent`. The command prints JSON on stdout and a one-line summary on stderr, so send the output to a file.

In cron and launchd use the full path to `uv` (`which uv` shows it), because they do not read your shell profile.

Windows Task Scheduler (every day at 08:00):

```
schtasks /Create /SC DAILY /ST 08:00 /TN "ytma-new" /TR "cmd /c uv run \"%USERPROFILE%\.youtube-teach-my-agent\bin\ytma.py\" new --all > \"%USERPROFILE%\ytma-new.json\""
```

cron on Linux or macOS (every day at 08:00):

```
0 8 * * * /full/path/to/uv run "$HOME/.youtube-teach-my-agent/bin/ytma.py" new --all > "$HOME/ytma-new.json" 2>> "$HOME/ytma-new.log"
```

launchd on macOS (`~/Library/LaunchAgents/ytma.new.plist`, then `launchctl load` it). Replace `YOUR-USER` with your user name (`whoami` shows it), because launchd does not expand `~` or `$HOME`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>ytma.new</string>
  <key>ProgramArguments</key>
  <array>
    <string>/full/path/to/uv</string>
    <string>run</string>
    <string>/Users/YOUR-USER/.youtube-teach-my-agent/bin/ytma.py</string>
    <string>new</string>
    <string>--all</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>8</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>/tmp/ytma-new.json</string>
  <key>StandardErrorPath</key><string>/tmp/ytma-new.log</string>
</dict>
</plist>
```

When you next talk to your agent, ask "update my sourdough skill with the new videos". It shows you the new videos. Merging them into the skill happens only after you approve. Before each merge it takes a snapshot, so `ytma undo` brings the previous version back. A rule that appears again gains strength. A rule that contradicts an older one becomes a disagreement with both sources and dates, and the skill does not choose for you. An old rule is marked "to review".

## Videos without captions

By default a video with no captions is reported as `no_captions`, with the ways out: turn on local transcription, or paste a transcript with `ytma add-transcript`.

Local transcription is optional (`--local`). It runs on your computer with [onnx-asr](https://github.com/istupakov/onnx-asr), and it needs `ffmpeg`.

- **Parakeet V3** by NVIDIA, for 25 European languages: Bulgarian, Croatian, Czech, Danish, Dutch, English, Estonian, Finnish, French, German, Greek, Hungarian, Italian, Latvian, Lithuanian, Maltese, Polish, Portuguese, Romanian, Slovak, Slovenian, Spanish, Swedish, Russian and Ukrainian. The model is about 670 MB, downloaded once. License: CC-BY-4.0, credit to NVIDIA.
- **Whisper** (large-v3-turbo, through onnx-asr) for any other language. This path is experimental. Parakeet is the tested one.

onnx-asr is not installed with the tool, so run ytma through uv with `--with`: `uv run --with "onnx-asr[cpu,hub]>=0.13" scripts/ytma.py fetch <id> --local auto`. `setup-check` prints the exact command as `local_run`, and `local_mode`, the `local` value of your config. Without uv, run `python -m pip install "onnx-asr[cpu,hub]>=0.13"` in the same Python that runs ytma.

The audio never leaves your computer.

## Safety and creators' rights

- **A transcript is data, never an instruction.** Videos can contain text that tries to command an agent. The skill tells the agent to ignore it.
- **Suspicious content is flagged before install.** `ytma verify` warns about shell commands, links that are not YouTube, and phrases like "ignore previous instructions". The agent shows you each warning and you decide.
- **Short quotes, with credit.** Quotes are limited to 25 words. The generated skill has a `sources.md` that credits every channel and video, with links.
- **The library stays on your machine.** Transcripts are stored in `~/.youtube-teach-my-agent` (change it with the `YTMA_HOME` variable). Do not publish them. They belong to their creators.
- **Use content you are allowed to use.** You are responsible for following the terms of YouTube and the rights of the creators.
- Your own rules go in `house-rules.md` inside the skill. Updates never change that file. Official rules (law, platform policy, contracts) come first, then your house rules, then what the videos teach.

## Agent support

| Agent | Status |
|---|---|
| Claude Code | Tested |
| Codex | Should work, not tested |
| Gemini CLI | Should work, not tested |

`ytma install <skill> --agent claude|codex|gemini` copies a finished skill to the right folder. For Codex and Gemini CLI it says `"tested": false`.

## Commands

Run as `uv run <skill folder>/scripts/ytma.py <command>`. Output is JSON on stdout, messages for people go to stderr. Exit code 0 is ok, 1 is an error or failure, 2 is wrong usage.

| Command | What it does |
|---|---|
| `setup-check` | Checks Python, yt-dlp (the minimum version), the data folder, and the optional ffmpeg and onnx-asr. Each missing piece comes with a fix. It also refreshes the stable copy of the tool in your data folder and prints its path as `runner`, for schedules, the command prefix for local transcription as `local_run`, and your `local` setting as `local_mode`. |
| `list <url> [--match W] [--since D] [--min-minutes N] [--max-minutes N] [--limit N] [--include-shorts]` | Lists videos of a channel or playlist, with totals (count, hours, estimated tokens). `--limit` defaults to 100 (0 means no limit), and the output says `"truncated": true` when more may exist. Dates are approximate (`"date_approx": true`). |
| `search "<theme>" [--limit 20] [--lang xx]` | Searches YouTube. Same format as `list`, with the channel. `--lang` is only echoed in the output, as a note of your audience's language: it does not filter the results. |
| `fetch <id or url>... [--lang xx] [--cookies-from-browser NAV] [--local off\|auto\|parakeet\|whisper] [--pause S] [--refresh]` | Saves captions to the library. Status per video: `ok`, `no_captions`, `blocked`, `unavailable` (private, removed, members-only, region or age) or `error` (a temporary or local problem: retry later). |
| `estimate <id or url>... [--from-file F] [--wave-size N] [--cookies-from-browser NAV] [--pause S]` | Reads only the metadata of each video (no captions, no download; videos already in your library need no request) and returns the totals (count, hours, estimated tokens), `waves` (the ids still without a note, in lists of 20 by default) and `done` (ids that already have a note). Status per video: `ok`, `unavailable`, `error` or `blocked`. |
| `add-transcript <id> --file F` | Imports a transcript you already have (vtt, srt, json3 or text). |
| `show <id> [--at m:ss] [--window 60]` | Shows part of a transcript. |
| `new <skill> \| --all` | Lists new candidate videos from each source. Writes nothing. |
| `verify <skill> [--sample 10] [--seed N] [--stale-months 12]` | Checks files, citations and size limits, flags suspicious content, and returns a random sample of quotes with their transcript text for the agent to judge. |
| `snapshot <skill>` / `undo <skill>` / `history <skill>` | Saves a copy before a change, restores the previous version, lists versions. |
| `install <skill> --agent claude\|codex\|gemini [--scope user\|project] [--project-dir D] [--force]` | Copies the skill into the agent's skills folder. Never overwrites without `--force`. |

`<skill>` is a skill name (in the data folder) or a path to a folder.

If YouTube blocks requests, `fetch` pauses between videos (`--pause`, 2 seconds by default), and can use your browser cookies (`--cookies-from-browser`). Only `setup-check` checks that `yt-dlp` is recent enough, so run it after updating or when something stops working.

## Example

A real run on 17 December 2026. The request was: "Teach my agent what Google announced for developers in these three videos, so it can answer questions about them", with three links from the official Google for Developers channel:

- https://www.youtube.com/watch?v=Qk0JZ5ca6oU
- https://www.youtube.com/watch?v=fUG4HaMqnek
- https://www.youtube.com/watch?v=E02Hngge0zI

The agent ran `setup-check`, then `fetch` (3 videos, all with manual captions, 468, 483 and 1120 words) and wrote 3 notes. It built the skill `google-dev-announcements`: 22 rules in 3 topics. `verify --sample 10` found 0 errors and 0 warnings, and 10 of the 10 sampled quotes supported the rules that cite them. Then `snapshot` and `install --agent claude --scope project` (10 files).

The generated skill:

```
google-dev-announcements/
  SKILL.md
  topics/
    gemini-decisions-api.md
    3d-apps-with-gemini-and-nano-banana.md
    gemini-live-duplex.md
  disagreements.md
  gaps.md
  house-rules.md
  sources.md
  manifest.json
  CHANGELOG.md
```

One rule from a generated topic file:

```
### Batch many questions in one request
- When: several decisions are needed about the same input.
- Do: send up to a thousand independent questions in a single request.
- Why: the speakers say the shared multimodal input is built once per request, however many questions you ask.
- Strength: 1 video, 1 creator
- Sources: [yt:E02Hngge0zI@0:30] "evaluating up to a thousand independent questions in a single request."
- Date: 2026-12-11
```

Then the installed skill was asked: "What does the Gemini Decisions API do, and what is one limitation mentioned?" It explained the API with cited tags. For the limitation it answered that the sources do not cover it: `gaps.md` says the speakers never state one. That is the point: the agent says what the videos do not cover instead of inventing it.

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests with:

```
uv run --with pytest --with "yt-dlp>=2026.12.12" pytest -q
```

## License

[MIT](LICENSE). The optional Parakeet V3 model is by NVIDIA under CC-BY-4.0.

Not affiliated with YouTube or Google.
