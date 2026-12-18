"""Command line entry: builds the parser from MODULES and runs one command.

Every module in MODULES exposes ``register(subparsers)``. A command handler is
attached with ``parser.set_defaults(func=handler)`` and is called as
``handler(args)``. It may return:

* a dict: printed as JSON on stdout; exit 1 when ``result["ok"] is False``;
* a ``(dict, exit_code)`` tuple;
* an int (the handler already printed what it wanted) or None (exit 0).

Raise ``CliError`` (exit 1) or ``UsageError`` (exit 2) for failures. Human
messages go to stderr through ``log``; machine output goes to stdout.
"""
import argparse
import importlib
import json
import sys

from . import __version__

MODULES = ["ytma_lib.setup_check", "ytma_lib.cmd_sources", "ytma_lib.cmd_estimate", "ytma_lib.cmd_skill"]


class CliError(Exception):
    code = 1


class UsageError(CliError):
    code = 2


def log(message):
    print(message, file=sys.stderr)


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    sys.stdout.flush()


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ytma",
        description="Turn YouTube videos into agent skills and keep them updated.",
    )
    parser.add_argument("--version", action="version", version=f"ytma {__version__}")
    subparsers = parser.add_subparsers(dest="command", metavar="<command>")
    for name in MODULES:
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name == name:  # module not written yet: skip it
                continue
            raise
        module.register(subparsers)
    return parser


def _handler(args):
    for attr in ("func", "handler", "run"):
        fn = getattr(args, attr, None)
        if callable(fn):
            return fn
    return None


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    fn = _handler(args)
    if fn is None:
        parser.print_help(sys.stderr)
        return 2
    try:
        result = fn(args)
    except UsageError as exc:
        log(f"error: {exc}")
        return exc.code
    except CliError as exc:
        log(f"error: {exc}")
        emit({"ok": False, "error": str(exc)})
        return exc.code
    except KeyboardInterrupt:
        log("interrupted")
        return 130
    if isinstance(result, tuple) and len(result) == 2:
        emit(result[0])
        return int(result[1])
    if isinstance(result, dict):
        emit(result)
        return 1 if result.get("ok") is False else 0
    return int(result or 0)
