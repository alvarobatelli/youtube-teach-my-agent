# Keeping a skill up to date

Read this when the user asks to update a skill, when a scheduled run reports new videos, or when the user wants to undo a change or remove a source.

The tool only lists and checks. The merge is yours, and the user approves what comes in.

## 1. Find new videos

- `ytma new <name>` for one skill, or `ytma new --all` for all skills in the data folder. It saves nothing and uses no AI.
- It checks each source: a channel through its long-form uploads feed (the 15 most recent, without Shorts; completed from the channel list if all 15 are new), a playlist through its list, a theme through search. A list of videos from the user is never extended. A source marked `"removed": true` is skipped.
- It skips videos already in `manifest.json` under `videos` (used or rejected). It applies the source filters and the `scope.exclude` words to titles only. The finer judgment is yours.
- A summary goes to stderr ("3 new videos for X, about 45 thousand tokens"). The candidates are in the JSON output.

If there are no candidates, tell the user the skill is up to date and stop.

## 2. Approve

Show the candidates as the approval list in `references/sources.md` (title, channel, date, length, why, totals). Drop the ones that are off topic, repeats, or too short. Wait for the user. **Every candidate the user declines MUST be recorded as `"status": "rejected"` in `manifest.json` under `videos`** (with the source index and today's date). That is the only thing that stops `ytma new` from offering it again next time. Do it even when the user declines the whole list.

## 3. Fetch and write notes

`ytma fetch <ids>` and one note per video, as in steps 3 and 4 of the main workflow. Handle failures the same way.

## 4. Snapshot, merge, version

1. `ytma snapshot <name>` first. It copies the current version to `history/`. Do this before any edit.
2. Merge the new notes using the rules in `references/skill-format.md`:
   - new rule: add it with its sources,
   - repeated rule: add the tags and raise the strength (n videos, m creators), update the date,
   - contradiction: write a divergence with both sources and dates, and do not choose,
   - rule whose newest source is old and about something that changes: mark "to review",
   - new gaps: add to `gaps.md`; remove a gap that new videos now fill.
3. Never edit `house-rules.md`. If a new rule conflicts with a house rule, keep both and say it in your message to the user.
4. Update `manifest.json`: add the videos (`used` or `rejected`, with the source index and today's date) and set the new `version`.
5. Update `sources.md` with the new credits.

Version number (semantic):
- patch (1.0.1): fixes and wording, no new videos,
- minor (1.1.0): new videos and new or stronger rules,
- major (2.0.0): the scope changed, or many rules were replaced.

## 5. CHANGELOG

Add an entry at the top of `CHANGELOG.md` for the new version, with the date and short lists: new rules, stronger rules, new divergences, rules marked to review, removed rules, removed sources. Name the video titles or ids that caused each change.

## 6. Verify and install

1. `ytma verify <name> --sample 10`. Fix errors until `ok` is true (this includes `{{` placeholders left in a file and files that are not part of a skill). Open every `quote-approximate` warning: compare the quote with the transcript (`ytma show <id> --at <m:ss>`) and copy it exactly, because one changed word can reverse the meaning. Show suspicious-content warnings to the user before installing. Judge the sample, as in step 6 of the main workflow.
2. For a major version, or after many changes, run the real task test again (step 7).
3. Tell the user what changed (counts and the three most important changes) and ask before installing over the existing install.
4. `ytma install <name> --agent claude` needs `--force` to overwrite an installed copy. Use it only when the user agrees.

## Waves of a large list

`ytma estimate` splits a large list into waves (see `references/sources.md`). Wave 1 is the normal workflow of the main file, steps 3 to 8, and ends with an installed skill. Every later wave follows this file from step 3:

1. Fetch only that wave's ids and write their notes (at most 5 subagents at the same time).
2. `ytma snapshot <name>`, then merge only that wave's notes into the existing topic files. Never load the notes of earlier waves or all notes at once: the topic files are the accumulated state, and a repeated rule gains strength by adding tags to the rule already there.
3. Add the wave's videos to `manifest.json` (`used`, with their source entry and today's date), update `sources.md`, raise the minor version, and add a CHANGELOG entry that names the wave ("wave 3 of 7") and the videos that changed something.
4. `ytma verify <name> --sample 10`, then install over the previous version. When the user chose "all waves", that choice covers `--force` for this skill, so do not ask again. If they chose to stop after one wave, ask before each next one.
5. Report the running position: waves done and left, videos done, and the `est_tokens` spent so far (the `est_tokens` of the first estimate minus the `totals.est_tokens` of a new `ytma estimate` on the same list, whose `done` holds what is finished).

The user can stop between waves. The skill stays valid and installed after every wave.

**Resume.** A video whose `library/<id>/note.md` exists is done: do not fetch it or write its note again. To continue after a stop, a crash or a new session, rerun `ytma estimate` on the same list and take the next list from `waves`. If notes exist for videos that `manifest.json` does not list yet (the run stopped between the notes and the merge), merge those notes first as a wave of their own, then continue.

## Undo

`ytma undo <name>` restores the previous version from `history/` and keeps the current one as `__undone`. Snapshot folders are named `<date and time to the microsecond>__<version>`, so they sort by time; `ytma history <name>` lists them oldest first. `ytma history <name>` lists the versions. After an undo, check that `manifest.json` is consistent with the restored files (the videos list) and tell the user what was restored. Install again if the user wants the older version live.

## Removing a source

1. `ytma snapshot <name>` first.
2. In `manifest.json`, set `"removed": true` on that source, for example `{"type": "channel", "url": "...", "channel_id": "UC...", "filters": {}, "removed": true}`. Never delete or reorder sources: `videos[...].source` is an index into the list, and moving a source would point the videos at the wrong one. Do not delete its videos from the library. Keep them used or mark them as the user wishes. `ytma new` skips a removed source from then on.
3. Run `ytma verify <name>`. It reports rules whose cited videos all came from removed sources (of any type) or were rejected. Show that list to the user and ask, rule by rule or in bulk, whether to keep or delete each one. A rule that is kept must still have at least one real source.
4. Update the manifest, `sources.md`, `CHANGELOG.md` and the version. Verify again, and install.

## Rejecting a video later

If the user decides a used video is wrong or bad, set its status to `rejected`, treat its rules like those of a removed source (step 3 above), and record it in the CHANGELOG.

## Scheduling

Scheduling is outside the skill. The README shows how to run `ytma new --all` from the Windows Task Scheduler, cron or launchd. Such a run only prints the candidates. When the user returns, show them the candidates and follow this file from step 2. Never merge new videos without approval.

The command to schedule is the same on every system, because `ytma setup-check` keeps a copy of the scripts in the data folder, at a path that does not change when the skill is updated or moved:

```
uv run <data folder>/bin/ytma.py new --all
```

- macOS and Linux: `uv run ~/.youtube-teach-my-agent/bin/ytma.py new --all`
- Windows: `uv run %USERPROFILE%\.youtube-teach-my-agent\bin\ytma.py new --all`

If the user set `YTMA_HOME`, use that folder instead of `~/.youtube-teach-my-agent`. A scheduled job has a short `PATH`, so cron users must write the full path of `uv` (run `which uv` and use what it prints, for example `/home/me/.local/bin/uv run /home/me/.youtube-teach-my-agent/bin/ytma.py new --all`). Run `ytma setup-check` once so the copy exists.
