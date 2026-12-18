# Choosing sources

Read this in step 2 and step 3 of the workflow.

## Three source modes

| Mode | What the user gives | Search? | Approval list? |
|---|---|---|---|
| List of videos | One or more video links or ids | No | No (cost check only) |
| Channel or playlist | A channel or playlist link | Listing only | Yes |
| Theme | Only a subject | Yes | Yes |

### A list of videos from the user is final

- Do not search for more videos. Do not filter. Do not drop videos you think are weak.
- Do not show an approval list. The user already chose. Do run `ytma estimate` and show the cost (section "Estimate and waves") before fetching.
- After the estimate, run `ytma fetch` wave by wave and read each result. Only check that each link works and warn about problems: unavailable, blocked, no captions.
- If a video looks off topic (from its title and the first lines of its transcript), say so in one line and keep it anyway.
- In the manifest, `sources` holds only `{"type": "video", "id": ...}` entries, one per video, and each video points to its entry with `source`. Do not add a channel, playlist or theme entry for a list of videos (`templates/manifest.json` shows a mixed example with all four types).
- The list never grows by itself. Later updates never add videos to it. The user adds more by sending more links.

### Channel or playlist

1. `ytma list <url>`. Useful filters: `--match <word>` (repeatable, matches the title), `--since <date>`, `--min-minutes N`, `--max-minutes N`, `--limit N`, `--include-shorts`. Shorts are left out by default.
2. The default is `--limit 100` (the newest ones; `--limit 0` means no limit). When the output has `"truncated": true`, more videos may exist: say so, then narrow with filters or raise `--limit`.
3. Each video has `in_library`. Videos already in the library cost nothing to fetch again. Dates in a listing are approximate (`"date_approx": true`, computed from "3 weeks ago" style text): good enough to sort and to pick recent videos, not to quote as exact.
4. Pick the videos that serve the theme (criteria below). Show the approval list. Wait.

### Theme only

1. Run `ytma search "<theme>" --limit 20`. Search more than once with different wordings (for example the main term, a how-to wording, a mistakes wording). To reach an audience in another language, write the query in that language. `--lang <code>` does not filter: YouTube is not asked about it, and the tool only echoes it as `lang` in the output. Judge the language of each result yourself, from its title and channel. Search in English too when the subject is global. Dates are approximate (`"date_approx": true`).
2. Pick by the criteria below. Show the approval list. Wait.

## Selection criteria (channel, playlist, theme)

- **Theme:** the title, description, chapters and the start of the captions answer the subject. Reject videos that only mention it.
- **Date:** prefer recent videos when the subject changes fast (platform rules, tools, prices). Age matters less for stable subjects.
- **Variety of creators:** prefer different creators, so that a rule repeated by several creators is stronger. Exception: when the user asked for one channel.
- **Depth:** a full lesson beats a short clip. Skip repeats: a live and its cut, the same video re-uploaded.
- **Captions:** a video with captions beats one without. A video without captions costs a local transcription or a manual paste.

Do not choose by view count or by how well known the creator is. Do not pad the list. Fewer good videos are better than many weak ones.

## The approval list

Show a table with one row per video:

| # | Title | Channel | Date | Length | Why it is on the list |
|---|---|---|---|---|---|

Under the table show the totals from the tool (`totals`: count, hours, est_tokens). `est_tokens` already includes the notes (see "Cost note"): quote it as is, never add the note cost again. Ask which rows to remove or add. Nothing is downloaded until the user approves. If the user removes rows, drop them. If the user asks for more, search again.

Keep the list short enough to read: about 10 to 30 videos for a first skill. If the totals look large for the user's plan, say so. Waves already give a smaller first batch (see "Estimate and waves").

Record the approved videos in the manifest later (step 5): status `used`. Every candidate that was shown and declined is recorded as `"status": "rejected"` in `videos`, so `ytma new` does not offer it again.

## Estimate and waves

Before step 3, always run `ytma estimate <ids or urls...>` on the final list: the user's own list, or the approved list of a channel, playlist or theme. For a long list write one id or link per line in a file and pass `--from-file <path>`. It asks YouTube only for metadata (no captions, no download), with the same `--pause` (default 2 seconds), `--cookies-from-browser` and stop-after-3-blocks rule as `fetch`. A video already in the library costs no request.

Output: `videos` (per video: `id`, `title`, `channel`, `duration_s`, `status`, `in_library`, `has_note`), `summary`, `totals`, `waves` and `done`.
- `status`: `ok`, `unavailable` (drop it), `error` (retry later) or `blocked` (same options as in "Fetching and failures"). A failed video is left out of `totals` and `waves`. The command exits 1 only for `blocked` or `error`, so retry those before you plan.
- `done`: ids that already have a note in the library. They cost nothing and are not in `waves`.
- `totals`: `count`, `hours` and `est_tokens` of the videos still to do (the ones in `waves`). `est_tokens` already includes the notes.
- `waves`: the ids still without a note, in the order you gave them, in lists of `--wave-size` (default 20).

Tell the user the count, hours, `est_tokens` and the number of waves. With one wave, go on. With more, ask: all waves (each one installed over the last), or stop after the first. The user can stop between waves. For a channel, playlist or theme, put the approved videos in priority order before you run the command, so wave 1 holds the best ones.

## Fetching and failures

`ytma fetch <ids or urls...>` saves captions in the library. Useful flags: `--lang <code>`, `--cookies-from-browser <browser>`, `--local off|auto|parakeet|whisper` (needs the `local_run` prefix from `setup-check`, see "Local transcription" below), `--pause <seconds>` (default 2), `--refresh`.

Caption policy (done by the tool, you do not choose): manual captions in the video's language, else automatic captions in the video's own language. Never a translated track. If a video has dubbed audio, the language of the video is the original one.

Each video returns a `status`:

| status | Meaning | What to tell the user and do |
|---|---|---|
| `ok` | Captions saved | Continue. Mention the caption source if it is automatic (names and numbers may be wrong). |
| `blocked` | YouTube refused the request | Say the site is rate limiting or asking for a login. Offer: retry later with a larger `--pause`, retry with `--cookies-from-browser <browser>` (the user names a browser where they are logged in to YouTube), or update yt-dlp (`python -m pip install -U "yt-dlp>=2026.12.12"`). Cookies stay on the user's machine. |
| `no_captions` | No usable captions | If the hint mentions a missing PO token, first retry with `--cookies-from-browser <browser>`. If the video language is unknown, retry with `--lang <code>`. Then offer, in this order: local transcription with `--local auto`, run with the `local_run` prefix (needs ffmpeg and onnx-asr, `setup-check` says if they are missing; the first run downloads a model of about 670 MB; slower than captions); paste a transcript the user already has and import it with `ytma add-transcript <id> --file <file>`; or skip the video. |
| `unavailable` | Private, removed, members-only, or blocked by region or age | Say so and drop the video. Only this status means the video is gone. |
| `error` | Something else went wrong: network, DNS, timeout, cookies, yt-dlp, local transcription | The video is not gone. Say what the `hint` says, and retry later. If it keeps failing, update yt-dlp. Do not drop it. |

Report every `unavailable` and every `error` to the user. Use the `hint` field of each result in your message. Fetch in small batches when the user's list is long, so one failure does not hide the rest.

### Local transcription

Local transcription covers 25 European languages with a Parakeet model (the tested path), and other languages with Whisper (experimental, less tested). It is optional, and off unless the user agrees. Say that automatic or local text has more errors than manual captions.

onnx-asr is not one of the tool's own dependencies, so a plain `python -m pip install` into some other Python does not reach `uv run`. Run ytma with the `local_run` value that `setup-check` prints, for example `uv run --with "onnx-asr[cpu,hub]>=0.13" "<path>/ytma.py" fetch <id> --local auto`. Without uv, install `onnx-asr[cpu,hub]>=0.13` with pip in the same Python that runs ytma. `setup-check` also prints `local_mode`, the `local` value of config.json (`off`, `auto`, `parakeet` or `whisper`).

## Cost note for the user

The tool's formula, stated once: `est_tokens` = 3.3 tokens per second of video (about 200 per minute, for reading the transcript) + 1,500 (for writing the note). It is already in every `est_tokens` of the output, per video and in `totals`, so do not add the notes again. `ytma estimate` gives it before step 3, always, and also splits the work into waves.
