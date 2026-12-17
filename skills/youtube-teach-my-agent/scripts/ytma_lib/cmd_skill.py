"""Commands about a generated skill: verify, snapshot, undo, history, install, new."""
from __future__ import annotations

from pathlib import Path

from . import manifest as mf


def _cli():
    from . import cli
    return cli


def _skill(arg: str) -> Path:
    try:
        return mf.resolve_skill(arg)
    except mf.SkillError as exc:
        raise _cli().CliError(str(exc)) from None


def _wrap(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except mf.SkillError as exc:
        raise _cli().CliError(str(exc)) from None


def cmd_verify(args):
    from . import verify
    skill = _skill(args.skill)
    result = _wrap(verify.verify, skill, sample=args.sample, seed=args.seed,
                   stale_months=args.stale_months)
    n_err, n_warn = len(result["errors"]), len(result["warnings"])
    _cli().log(f"verify {skill.name}: {n_err} error(s), {n_warn} warning(s)")
    return result


def cmd_snapshot(args):
    from . import history
    skill = _skill(args.skill)
    dest = _wrap(history.snapshot, skill)
    return {"ok": True, "snapshot": dest.name, "path": str(dest)}


def cmd_undo(args):
    from . import history
    skill = _skill(args.skill)
    return {"ok": True, **_wrap(history.undo, skill)}


def cmd_history(args):
    from . import history
    skill = _skill(args.skill)
    snapshots = _wrap(history.history, skill)
    return {"ok": True, "skill": mf.skill_name(skill), "snapshots": snapshots}


def cmd_install(args):
    from . import install
    skill = _skill(args.skill)
    project = Path(args.project_dir).expanduser() if args.project_dir else None
    result = _wrap(install.install, skill, args.agent, scope=args.scope, project_dir=project,
                   force=args.force)
    if not result["tested"]:
        _cli().log(result["note"])
    if result["skipped"]:
        _cli().log("not copied (not part of a skill): " + ", ".join(result["skipped"]))
    return {"ok": True, **result}


def _new_one(skill_dir: Path, cookies):
    from . import newvideos
    result = _wrap(newvideos.new_for_skill, skill_dir, cookies=cookies)
    result["ok"] = not any(s["error"] for s in result["sources"])
    _cli().log(newvideos.summary_line(result))
    for s in result["sources"]:
        if s["error"]:
            _cli().log(f"  source {s['index']} ({s['type']}) failed: {s['error']}")
    return result


def cmd_new(args):
    from . import config, newvideos
    cli = _cli()
    if bool(args.skill) == bool(args.all):
        raise cli.UsageError("give a skill name or --all, not both and not neither")
    cookies = args.cookies_from_browser or config.load_config().get("cookies_from_browser")
    if args.skill:
        return _new_one(_skill(args.skill), cookies)
    results = []
    for skill_dir in newvideos.list_skill_dirs():
        try:
            results.append(_new_one(skill_dir, cookies))
        except cli.CliError as exc:
            cli.log(f"{skill_dir.name}: {exc}")
            results.append({"skill": skill_dir.name, "ok": False, "error": str(exc)})
    if not results:
        cli.log(f"no skills found in {mf.skills_dir()}")
    return {"ok": all(r["ok"] for r in results), "skills": results}


def register(subparsers):
    p = subparsers.add_parser("verify", help="check a skill against its sources")
    p.add_argument("skill", help="skill name or folder path")
    p.add_argument("--sample", type=int, default=0, metavar="N",
                   help="also return N random citations with the transcript excerpt (+/-30 s)")
    p.add_argument("--seed", type=int, default=None, help="seed for --sample")
    p.add_argument("--stale-months", type=int, default=12, metavar="N",
                   help="warn about rules whose newest video is older than N months")
    p.set_defaults(func=cmd_verify)

    p = subparsers.add_parser("snapshot", help="copy the skill's current state to history")
    p.add_argument("skill")
    p.set_defaults(func=cmd_snapshot)

    p = subparsers.add_parser("undo", help="restore the latest snapshot (current state is kept)")
    p.add_argument("skill")
    p.set_defaults(func=cmd_undo)

    p = subparsers.add_parser("history", help="list the skill's snapshots")
    p.add_argument("skill")
    p.set_defaults(func=cmd_history)

    p = subparsers.add_parser("install", help="copy the skill into an agent's skills folder")
    p.add_argument("skill")
    p.add_argument("--agent", required=True, choices=["claude", "codex", "gemini"])
    p.add_argument("--scope", choices=["user", "project"], default="user")
    p.add_argument("--project-dir", metavar="D", help="project folder for --scope project")
    p.add_argument("--force", action="store_true", help="replace an existing install")
    p.set_defaults(func=cmd_install)

    p = subparsers.add_parser("new", help="list videos a skill has not seen yet (writes nothing)")
    p.add_argument("skill", nargs="?", help="skill name or folder path")
    p.add_argument("--all", action="store_true", help="every skill in the data folder")
    p.add_argument("--cookies-from-browser", metavar="NAV", default=None)
    p.set_defaults(func=cmd_new)
