# Installing a generated skill

Read this in step 8 of the workflow.

`ytma install <name> --agent claude|codex|gemini [--scope user|project] [--project-dir <dir>] [--force]` copies the working copy of the skill (`<data folder>/skills/<name>/`) into the folder where that agent looks for skills. The working copy stays where it is. Installing is only a copy, and it copies only the files of a skill: `SKILL.md`, `topics/*.md`, `disagreements.md`, `gaps.md`, `house-rules.md`, `sources.md`, `manifest.json` and `CHANGELOG.md`. Anything else in the folder (and any link) is left out and listed in `skipped`.

## Where it goes

| Agent | Scope | Folder |
|---|---|---|
| Claude Code | user (default) | `~/.claude/skills/<name>` |
| Claude Code | project | `<project dir>/.claude/skills/<name>` |
| Codex | user | `~/.codex/skills/<name>` |
| Gemini CLI | user | `~/.gemini/skills/<name>` |

For `--scope project`, pass `--project-dir <dir>`, the root of the project where the skill should be available. Ask the user which scope they want: a user skill is available in every project, a project skill only in that project (and can be committed with it, so check the content and the credits first).

## Support level

- Claude Code is tested.
- Codex and Gemini CLI should work, but have not been tested. The command answers with `"tested": false` for them. Tell the user that, and ask them to report what happens.

## Steps

1. Run `ytma verify <name>` and be sure `ok` is true and every suspicious-content warning has been answered by the user.
2. Run `ytma snapshot <name>`.
3. Run the install command. If the folder already exists the tool refuses. Do not add `--force` on your own. Tell the user an older copy exists and ask.
4. Tell the user where the skill is and that it is loaded in new sessions. In the current session, the agent may need to be restarted or the skills reloaded.
5. Offer to run the real task test (step 7 of the workflow) against the installed copy if it was only run on the working copy.

## Updating an installed skill

After an update, install again with `--force` (with the user's consent). The previous installed content is replaced by the new working copy. The history in `<data folder>/history/<name>/` keeps older versions.

## Sharing a skill

The user may give the installed skill folder to a colleague. It holds rules, short quotes and credits, and no transcripts. The colleague copies it into their agent's skills folder. They will not have the library, so `ytma verify` cannot check citations on their side, and updates need the data folder of the person who made it.
