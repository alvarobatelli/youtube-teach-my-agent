# Changelog

## 0.1.2 (unreleased)

Local transcription now works through uv.

- Fix: every hint told you to `python -m pip install "onnx-asr[cpu,hub]"`, but that installs into another Python, and `uv run scripts/ytma.py` runs in its own isolated environment, so `setup-check` kept saying onnx-asr was missing. The hints now say to run ytma with `uv run --with "onnx-asr[cpu,hub]>=0.13" scripts/ytma.py ...` (or, without uv, to pip install it in the same Python that runs ytma).
- `setup-check` prints `local_run`, the exact command prefix for local transcription (it uses the stable runner when there is one), and `local_mode`, the `local` value of config.json.
- Fix: the Parakeet model is pinned to revision `96a516af41686ac16739edcdf3f3292d8cab5789`. The upstream int8 files were re-exported on 2026-12-16 and return garbage text for non-English audio. The pin needs onnx-asr 0.13 or newer (`revision=`), so the spec is now `onnx-asr[cpu,hub]>=0.13`. Whisper stays unpinned.
- onnx-asr stays out of the script header on purpose: most users never need it, so they never download onnxruntime.
- Docs: the Whisper path (languages Parakeet does not cover) is marked experimental. Parakeet is the tested path.

## 0.1.1 (unreleased)

Waves for large lists.

- New command `ytma estimate`: reads only the metadata of each video (no captions, no download) and returns the totals (count, hours, estimated tokens), the `waves` (ids still without a note, 20 per wave by default, `--wave-size`) and `done` (ids that already have a note). It accepts `--from-file`, `--pause` and `--cookies-from-browser`, and stops after 3 blocks in a row like `fetch`.
- The skill now always runs `estimate` before fetching, including for a list of videos the user gave, and asks whether to run all waves or stop after the first.
- Wave 1 produces an installed skill; each next wave is added like an update (snapshot, merge only that wave's notes, verify, CHANGELOG entry). Notes are never loaded all at once.
- At most 5 note subagents run at the same time.
- A video whose note exists in the library counts as done, so an interrupted run resumes with a new `estimate`.

## 0.1.0 (unreleased)

First version.

- Skill that teaches an agent a subject from YouTube videos: your own list, a channel or playlist, or just a theme.
- `ytma` command line tool, shipped inside the skill folder: `setup-check`, `list`, `search`, `fetch`, `add-transcript`, `show`, `new`, `verify`, `snapshot`, `undo`, `history`, `install`.
- Captions only in the video's own language, never a translated track.
- Optional local transcription for videos without captions (Parakeet V3 and Whisper through onnx-asr).
- Every generated rule carries a citation tag, `[yt:<id>@m:ss]`, with an optional short quote.
- `verify` checks the skill against the library and flags suspicious content before install.
- `new` lists new videos from your sources without using AI and without writing anything.
- `snapshot` and `undo` keep the history of each skill.
- `list` returns at most 100 videos by default and says `"truncated": true` when more may exist. Dates in `list` and `search` are approximate (`"date_approx": true`).
- `fetch` reports `error` (retry later) apart from `unavailable` (private, removed, members-only, region or age), and one failing video never stops the batch or the JSON output.
- Captions are read even when a video has no playable format, and a missing PO token is reported with the cookies option.
- `setup-check` keeps a stable copy of the tool in the data folder and prints it as `runner`, for schedules.
