"""Optional local transcription for videos without captions.

Needs ffmpeg on PATH and onnx-asr (>= 0.13), imported only when used. onnx-asr is not in the
PEP 723 header on purpose (most users never need it), so run ytma with uv and --with (see ONNX_HINT).
Parakeet V3 covers 25 European languages and is the tested path; other languages use Whisper (experimental).
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import captions, youtube

PARAKEET_MODEL = "nemo-parakeet-tdt-0.6b-v3"
# Pinned: the upstream int8 files re-exported on 2026-12-16 return wrong text for non-English audio.
PARAKEET_REVISION = "96a516af41686ac16739edcdf3f3292d8cab5789"
WHISPER_MODEL = "onnx-community/whisper-large-v3-turbo"
PARAKEET_LANGS = frozenset(
    "bg hr cs da nl en et fi fr de el hu it lv lt mt pl pt ro sk sl es sv ru uk".split()
)
MODES = ("auto", "parakeet", "whisper")
ONNX_SPEC = "onnx-asr[cpu,hub]>=0.13"
ONNX_HINT = (f'Run ytma with uv: uv run --with "{ONNX_SPEC}" scripts/ytma.py <command> ... '
             f'Without uv, run python -m pip install "{ONNX_SPEC}" in the same Python that runs ytma')


def local_run_prefix(script_path):
    """The exact command prefix that runs ytma with local transcription available."""
    return f'uv run --with "{ONNX_SPEC}" "{script_path}"'


class TranscribeError(Exception):
    """Local transcription is not possible (a tool is missing, the language is not covered)."""


class TranscribeFailed(TranscribeError):
    """The tools are there but a run failed (model download, onnxruntime, ffmpeg): an error, not "no captions"."""


def choose_engine(lang, mode="auto"):
    """(engine, model_id) for a language code and a mode (auto|parakeet|whisper)."""
    base = (lang or "").lower().split("-")[0]
    if mode == "whisper":
        return "whisper", WHISPER_MODEL
    if mode == "parakeet":
        if base not in PARAKEET_LANGS:
            raise TranscribeError(f"Parakeet does not cover language {lang!r}; use --local whisper")
        return "parakeet", PARAKEET_MODEL
    if mode == "auto":
        return ("parakeet", PARAKEET_MODEL) if base in PARAKEET_LANGS else ("whisper", WHISPER_MODEL)
    raise TranscribeError(f"unknown local mode: {mode!r}")


def segments_from_results(results):
    """onnx-asr results (objects with start, end, text) -> [(start_s, text)]."""
    out = []
    for item in results:
        text = " ".join(str(getattr(item, "text", "")).split())
        if text:
            out.append((float(item.start), text))
    return out


def recognize(wav_path, engine, model_id):
    """Run onnx-asr with the Silero VAD (handles long audio). Returns segments."""
    try:
        import onnx_asr
    except ImportError as exc:
        raise TranscribeError(f"onnx-asr is not installed in this Python. {ONNX_HINT}") from exc
    except Exception as exc:  # a broken onnxruntime install fails while importing
        raise TranscribeFailed(f"onnx-asr could not start ({type(exc).__name__}: {str(exc)[:200]})") from exc
    kwargs = {"quantization": "int8", "revision": PARAKEET_REVISION} if engine == "parakeet" else {}
    try:
        asr = onnx_asr.load_model(model_id, **kwargs)
        vad = onnx_asr.load_vad("silero")
        return segments_from_results(asr.with_vad(vad).recognize(str(wav_path)))
    except Exception as exc:  # model download, onnxruntime
        raise TranscribeFailed(f"the speech model failed ({type(exc).__name__}: {str(exc)[:200]}). "
                               "The first run downloads about 670 MB: check the connection and free disk space") from exc


def has_onnx_asr():
    if "onnx_asr" in sys.modules:
        return True
    return importlib.util.find_spec("onnx_asr") is not None


def to_wav(source, target):
    """ffmpeg: any audio -> 16 kHz mono wav."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise TranscribeError("ffmpeg not found on PATH; install it (https://ffmpeg.org) or import a transcript with add-transcript")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(source), "-ar", "16000", "-ac", "1", "-f", "wav", str(target)]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise TranscribeFailed(f"could not run ffmpeg: {exc}") from exc
    if done.returncode != 0:
        raise TranscribeFailed(f"ffmpeg failed: {(done.stderr or '').strip()[:300]}")


def download_audio(video_id, folder, cookies=None):
    """Best audio stream of a video into folder; returns the file path."""
    opts = youtube.base_opts(cookies, skip_download=False, format="bestaudio/best",
                             outtmpl=str(Path(folder) / "audio.%(ext)s"))
    try:
        with youtube.make_ydl(opts) as ydl:
            ydl.download([youtube.video_url(video_id)])
    except youtube.YtError:
        raise
    except Exception as exc:
        raise youtube._wrap(exc) from exc
    files = sorted(Path(folder).glob("audio.*"))
    if not files:
        raise TranscribeFailed("audio download produced no file")
    return files[0]


def transcribe_video(video_id, lang, mode="auto", cookies=None):
    """Download audio, transcribe locally. Returns (blocks, caption_source)."""
    engine, model_id = choose_engine(lang, mode)
    if not shutil.which("ffmpeg"):
        raise TranscribeError("ffmpeg not found on PATH; install it (https://ffmpeg.org) or import a transcript with add-transcript")
    if not has_onnx_asr():
        raise TranscribeError(f"onnx-asr is not installed in this Python. {ONNX_HINT}")
    with tempfile.TemporaryDirectory(prefix="ytma-") as folder:
        audio = download_audio(video_id, folder, cookies)
        wav = Path(folder) / "audio16k.wav"
        to_wav(audio, wav)
        segments = recognize(wav, engine, model_id)
    blocks = captions.build_blocks(segments)
    if not blocks:
        raise TranscribeError("local transcription found no speech")
    return blocks, f"local-{engine}"
