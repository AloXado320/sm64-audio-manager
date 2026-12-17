"""Preview sequences and sound effects with libaseq and Qt's WAV playback."""

import os
import shutil
import sys
import tempfile
import wave

from Qt import QtCore

# Lengths of rendered previews, in seconds.
PREVIEW_SECONDS = 20.0
SFX_PREVIEW_SECONDS = 5.0
SFX_TAIL_SECONDS = 0.25


class PreviewError(RuntimeError):
    pass


def _libaseq_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(here), "lib", "libaseq")


def _load_libaseq():
    libDir = _libaseq_dir()
    if libDir not in sys.path:
        sys.path.insert(0, libDir)

    try:
        import libaseq
    except ImportError as exc:
        raise PreviewError("libaseq Python bindings were not found (%s)" % exc)
    return libaseq


def _load_seq_encoder():
    srcDir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if srcDir not in sys.path:
        sys.path.insert(0, srcDir)

    try:
        import seq_encoder
    except ImportError as exc:
        raise PreviewError("seq_encoder.py was not found (%s)" % exc)
    return seq_encoder


def _sound_root(decomp):
    return os.path.join(decomp, "sound")


def _sample_dir(decomp):
    soundRoot = _sound_root(decomp)
    buildSamples = os.path.join(decomp, "build", "us_pc", "sound", "samples")
    return buildSamples if os.path.isdir(buildSamples) else os.path.join(soundRoot, "samples")


def _preview_error(exc):
    message = str(exc)
    if "shared library not found" in message:
        message = (
            "the libaseq native library was not found. Place "
            "libaseq.dll/.so/.dylib in src/lib/libaseq/lib or set "
            "LIBASEQ_LIBRARY."
        )
    return PreviewError(message)


class _WavPreview:
    """Shared QSoundEffect playback and temporary-file handling."""

    def __init__(self, parent=None, on_state_changed=None):
        self._parent = parent
        self._on_state_changed = on_state_changed
        self._effect = None
        self._engine = None
        self._tempPath = None
        self._tempDir = None
        self._playing = False
        self._started = False
        self._stopping = False

    def is_playing(self):
        return self._playing

    def __del__(self):
        try:
            self.stop()
        except Exception:
            pass

    def _ensure_effect(self):
        if self._effect is None:
            try:
                from Qt import QtMultimedia
            except ImportError as exc:
                raise PreviewError("QtMultimedia is not available (%s)" % exc)

            self._effect = QtMultimedia.QSoundEffect(self._parent)
            self._effect.setVolume(1.0)
            self._effect.playingChanged.connect(self._playing_changed)

        return self._effect

    def _notify(self):
        if self._on_state_changed is not None:
            self._on_state_changed(self._playing)

    def _playing_changed(self):
        if self._stopping or self._effect is None:
            return

        playing = bool(self._effect.isPlaying())
        if playing:
            self._started = True
            if not self._playing:
                self._playing = True
                self._notify()
            return

        if self._started:
            # Playback reached the end of the rendered preview
            self._started = False
            self._stopping = True
            try:
                self._cleanup()
            finally:
                self._stopping = False
            self._playing = False
            self._notify()

    def _start_file(self, path):
        effect = self._ensure_effect()
        effect.setSource(QtCore.QUrl.fromLocalFile(path))
        self._started = False
        self._playing = True
        self._notify()
        effect.play()

    def stop(self):
        self._stopping = True
        try:
            if self._effect is not None:
                self._effect.stop()
            self._cleanup()
        finally:
            self._stopping = False

        if self._playing or self._started:
            self._playing = False
            self._started = False
            self._notify()

    def _cleanup(self):
        engine = self._engine
        self._engine = None
        if engine is not None:
            try:
                engine.close()
            except Exception:
                pass

        tempDir = self._tempDir
        self._tempDir = None
        tempPath = self._tempPath
        self._tempPath = None
        if tempDir is not None:
            shutil.rmtree(tempDir, ignore_errors=True)
        elif tempPath is not None:
            try:
                os.remove(tempPath)
            except OSError:
                pass

        if self._effect is not None:
            self._effect.setSource(QtCore.QUrl())


class SequencePreview(_WavPreview):
    """Renders one sequence to a temporary WAV and plays it."""

    def play(self, decomp, sequenceKey, seconds=None):
        self.stop()

        if seconds is None:
            seconds = PREVIEW_SECONDS
        seconds = max(0.1, float(seconds))

        self._ensure_effect()
        libaseq = _load_libaseq()

        soundRoot = _sound_root(decomp)
        engine = None
        tempPath = None
        try:
            engine = libaseq.Libaseq(soundRoot, "us", auto_build=False)
            engine.set_bank_dir(os.path.join(soundRoot, "sound_banks"))
            engine.set_sample_dir(_sample_dir(decomp))
            engine.set_sequence_dir(os.path.join(soundRoot, "sequences", "us"))
            engine.set_sequences_json(os.path.join(soundRoot, "sequences.json"))

            sequenceId = engine.load_sequence(sequenceKey)
            engine.play(0, sequenceId)

            fd, tempPath = tempfile.mkstemp(prefix="sm64_seq_preview_", suffix=".wav")
            os.close(fd)
            engine.render_wav(tempPath, seconds)
        except Exception as exc:
            if tempPath is not None:
                try:
                    os.remove(tempPath)
                except OSError:
                    pass
            if engine is not None:
                try:
                    engine.close()
                except Exception:
                    pass
            raise _preview_error(exc)

        self._engine = engine
        self._tempPath = tempPath
        self._start_file(tempPath)


class SfxPreview(_WavPreview):
    """Assembles 00_sound_player and plays one sound effect."""

    def play(self, decomp, bank, soundId, priority=0x80, flags=0x80, seconds=None):
        self.stop()

        if seconds is None:
            seconds = SFX_PREVIEW_SECONDS
        seconds = max(0.1, float(seconds))
        flags = int(flags) & 0xFFFFFFFF

        self._ensure_effect()
        libaseq = _load_libaseq()
        seq_encoder = _load_seq_encoder()

        soundRoot = _sound_root(decomp)
        sourceS = os.path.join(soundRoot, "sequences", "00_sound_player.s")
        tempDir = tempfile.mkdtemp(prefix="sm64_sfx_preview_")
        m64Path = os.path.join(tempDir, "00_sound_player.m64")
        wavPath = os.path.join(tempDir, "preview.wav")

        engine = None
        try:
            seq_encoder.encode(
                sourceS, m64Path, version="us",
                include_dirs=[os.path.join(decomp, "include"), decomp],
            )

            engine = libaseq.Libaseq(soundRoot, "us", auto_build=False)
            engine.set_bank_dir(os.path.join(soundRoot, "sound_banks"))
            engine.set_sample_dir(_sample_dir(decomp))
            engine.set_sequences_json(os.path.join(soundRoot, "sequences.json"))
            engine.set_sequence_dir(tempDir)
            engine.set_sound_player("00_sound_player")

            sequenceId = engine.load_sound_player()
            engine.play(2, sequenceId)
            engine.play_sound(int(bank), int(soundId), int(priority), flags)

            self._render_sfx(engine, wavPath, int(bank), seconds, flags)
        except Exception as exc:
            if engine is not None:
                try:
                    engine.close()
                except Exception:
                    pass
            shutil.rmtree(tempDir, ignore_errors=True)
            raise _preview_error(exc)

        self._engine = engine
        self._tempPath = wavPath
        self._tempDir = tempDir
        self._start_file(wavPath)

    def _render_sfx(self, engine, path, bank, seconds, flags):
        rate = engine.sample_rate
        frameSize = engine.samples_per_frame or 528
        maxFrames = max(1, int(round(seconds * rate)))
        tailFrames = int(round(SFX_TAIL_SECONDS * rate))
        discrete = bool(flags & 0x80)

        total = 0
        finished = False
        with wave.open(path, "wb") as out:
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(rate)

            while total < maxFrames:
                chunk = min(frameSize, maxFrames - total)
                out.writeframesraw(engine.render(chunk))
                total += chunk
                if discrete and not engine.sound_active(bank):
                    finished = True
                    break

            if finished:
                while tailFrames > 0:
                    chunk = min(frameSize, tailFrames)
                    out.writeframesraw(engine.render(chunk))
                    total += chunk
                    tailFrames -= chunk
