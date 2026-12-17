# Changelog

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
