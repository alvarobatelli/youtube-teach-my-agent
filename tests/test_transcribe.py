import sys
import types
from types import SimpleNamespace

import pytest

from ytma_lib import transcribe


def test_parakeet_covers_the_25_languages():
    assert len(transcribe.PARAKEET_LANGS) == 25
    assert transcribe.choose_engine("pt-BR") == ("parakeet", "nemo-parakeet-tdt-0.6b-v3")
    assert transcribe.choose_engine("uk", "auto")[0] == "parakeet"


def test_other_languages_use_whisper():
    assert transcribe.choose_engine("ja") == ("whisper", "onnx-community/whisper-large-v3-turbo")
    assert transcribe.choose_engine(None)[0] == "whisper"
    assert transcribe.choose_engine("pt", "whisper")[0] == "whisper"


def test_forced_parakeet_refuses_unsupported_language():
    with pytest.raises(transcribe.TranscribeError):
        transcribe.choose_engine("ja", "parakeet")
    with pytest.raises(transcribe.TranscribeError):
        transcribe.choose_engine("en", "nope")


def test_segments_from_results_skips_empty_text():
    results = [SimpleNamespace(start=0.0, end=2.0, text=" hello   there "),
               SimpleNamespace(start=2.0, end=3.0, text="  "),
               SimpleNamespace(start=31.5, end=40.0, text="next")]
    assert transcribe.segments_from_results(results) == [(0.0, "hello there"), (31.5, "next")]


def fake_onnx_asr(calls):
    class Vad: pass

    class Chain:
        def recognize(self, path):
            calls.append(("recognize", path))
            return [SimpleNamespace(start=1.0, end=3.0, text="fake speech"),
                    SimpleNamespace(start=40.0, end=45.0, text="more speech")]

    class Asr:
        def with_vad(self, vad):
            calls.append(("with_vad", isinstance(vad, Vad)))
            return Chain()

    module = types.ModuleType("onnx_asr")
    module.load_model = lambda name, **kw: calls.append(("load_model", name, kw)) or Asr()
    module.load_vad = lambda name: calls.append(("load_vad", name)) or Vad()
    return module


def test_recognize_uses_vad_and_int8_for_parakeet(monkeypatch):
    calls = []
    monkeypatch.setitem(sys.modules, "onnx_asr", fake_onnx_asr(calls))
    segments = transcribe.recognize("a.wav", "parakeet", transcribe.PARAKEET_MODEL)
    assert segments == [(1.0, "fake speech"), (40.0, "more speech")]
    kwargs = {"quantization": "int8", "revision": transcribe.PARAKEET_REVISION}
    assert ("load_model", "nemo-parakeet-tdt-0.6b-v3", kwargs) in calls
    assert transcribe.PARAKEET_REVISION == "96a516af41686ac16739edcdf3f3292d8cab5789"
    assert ("load_vad", "silero") in calls and ("with_vad", True) in calls and ("recognize", "a.wav") in calls


def test_recognize_whisper_has_no_quantization(monkeypatch):
    calls = []
    monkeypatch.setitem(sys.modules, "onnx_asr", fake_onnx_asr(calls))
    transcribe.recognize("a.wav", "whisper", transcribe.WHISPER_MODEL)
    assert ("load_model", "onnx-community/whisper-large-v3-turbo", {}) in calls


def test_transcribe_video_builds_blocks_and_source(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setitem(sys.modules, "onnx_asr", fake_onnx_asr(calls))
    monkeypatch.setattr(transcribe.shutil, "which", lambda name: "/bin/ffmpeg")
    monkeypatch.setattr(transcribe, "download_audio", lambda vid, folder, cookies=None: tmp_path / "audio.webm")
    monkeypatch.setattr(transcribe, "to_wav", lambda src, dst: None)
    blocks, source = transcribe.transcribe_video("aaaaaaaaaaa", "en")
    assert source == "local-parakeet"
    assert blocks == [(1, "fake speech"), (40, "more speech")]
    _, source = transcribe.transcribe_video("aaaaaaaaaaa", "ja")
    assert source == "local-whisper"


def test_model_and_runtime_failures_become_transcribe_failed(monkeypatch):
    module = fake_onnx_asr([])

    def broken(name, **kw):
        raise RuntimeError("download interrupted")

    module.load_model = broken
    monkeypatch.setitem(sys.modules, "onnx_asr", module)
    with pytest.raises(transcribe.TranscribeFailed, match="download interrupted"):
        transcribe.recognize("a.wav", "parakeet", transcribe.PARAKEET_MODEL)


def test_ffmpeg_runs_with_utf8_replace_and_failures_are_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(transcribe.shutil, "which", lambda name: "/bin/ffmpeg")
    seen = {}

    def fake_run(cmd, **kwargs):
        seen.update(kwargs)
        return SimpleNamespace(returncode=1, stderr=None)

    monkeypatch.setattr(transcribe.subprocess, "run", fake_run)
    with pytest.raises(transcribe.TranscribeFailed, match="ffmpeg failed"):
        transcribe.to_wav(tmp_path / "a.webm", tmp_path / "a.wav")
    assert seen["encoding"] == "utf-8" and seen["errors"] == "replace"

    def cannot_start(cmd, **kwargs):
        raise OSError("exec format error")

    monkeypatch.setattr(transcribe.subprocess, "run", cannot_start)
    with pytest.raises(transcribe.TranscribeFailed, match="exec format error"):
        transcribe.to_wav(tmp_path / "a.webm", tmp_path / "a.wav")


def test_transcribe_video_explains_missing_tools(monkeypatch):
    monkeypatch.setattr(transcribe.shutil, "which", lambda name: None)
    with pytest.raises(transcribe.TranscribeError, match="ffmpeg"):
        transcribe.transcribe_video("aaaaaaaaaaa", "en")
    monkeypatch.setattr(transcribe.shutil, "which", lambda name: "/bin/ffmpeg")
    monkeypatch.delitem(sys.modules, "onnx_asr", raising=False)
    monkeypatch.setattr(transcribe.importlib.util, "find_spec", lambda name: None)
    with pytest.raises(transcribe.TranscribeError, match="onnx-asr") as caught:
        transcribe.transcribe_video("aaaaaaaaaaa", "en")
    assert transcribe.ONNX_HINT in str(caught.value) and "uv run --with" in str(caught.value)
