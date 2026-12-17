# Contributing

Thanks for helping. Bug reports, ideas and pull requests are welcome.

## Run the tests

You need [uv](https://docs.astral.sh/uv/). From the repository root:

```
uv run --with pytest --with "yt-dlp>=2026.12.12" pytest -q
```

No test uses the network. Tests never call YouTube. Use small synthetic fixtures in `tests/fixtures`.

## Layout

- `skills/youtube-teach-my-agent/SKILL.md` and `references/`, `templates/`: the instructions the agent follows.
- `skills/youtube-teach-my-agent/scripts/`: the `ytma` command line tool.
- `tests/`: pytest tests.

## Rules for code

- Python 3.11 or newer. Standard library plus `yt-dlp`. Anything else (`onnx-asr`, `numpy`) is imported late, only on the optional local transcription path.
- Keep each `.py` file at or under 300 lines.
- Commands print JSON on stdout and messages for people on stderr. Exit code 0 is ok, 1 is an error, 2 is wrong usage.
- Do not change command names, folder names, file formats or the citation tag without opening an issue first. Skills people already made depend on them.

## Rules for text

- Plain, short sentences. No dashes used as punctuation: use periods or commas.
- Do not overclaim. If something is untested, say it is untested.

## Pull requests

- One change per pull request.
- Add or update tests for what you change.
- Do not include real transcripts or private data in fixtures, issues or pull requests. Transcripts belong to their creators.
