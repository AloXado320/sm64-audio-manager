"""Preview streamed sequences with libaseq and Qt's WAV playback."""

import os
import sys
import tempfile

from Qt import QtCore

# Length of a rendered preview, in seconds.
PREVIEW_SECONDS = 20.0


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


class SequencePreview:
    """Renders one sequence to a temporary WAV and plays it with QSoundEffect."""

    def __init__(self, parent=None, on_state_changed=None):
        self._parent = parent
        self._on_state_changed = on_state_changed
        self._effect = None
        self._engine = None
        self._tempPath = None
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

    def play(self, decomp, sequenceKey, seconds=None):
        self.stop()

        if seconds is None:
            seconds = PREVIEW_SECONDS
        seconds = max(0.1, float(seconds))

        effect = self._ensure_effect()
        libaseq = _load_libaseq()

        soundRoot = os.path.join(decomp, "sound")
        buildSamples = os.path.join(decomp, "build", "us_pc", "sound", "samples")
        sampleDir = buildSamples if os.path.isdir(buildSamples) else os.path.join(soundRoot, "samples")

        engine = None
        tempPath = None
        try:
            engine = libaseq.Libaseq(soundRoot, "us", auto_build=False)
            engine.set_bank_dir(os.path.join(soundRoot, "sound_banks"))
            engine.set_sample_dir(sampleDir)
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

            message = str(exc)
            if "shared library not found" in message:
                message = (
                    "the libaseq native library was not found. Place "
                    "libaseq.dll/.so/.dylib in src/lib/libaseq/lib or set "
                    "LIBASEQ_LIBRARY."
                )
            raise PreviewError(message)

        self._engine = engine
        self._tempPath = tempPath

        effect.setSource(QtCore.QUrl.fromLocalFile(tempPath))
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
                engine.stop(0)
            except Exception:
                pass
            try:
                engine.close()
            except Exception:
                pass

        path = self._tempPath
        self._tempPath = None
        if path is not None:
            try:
                os.remove(path)
            except OSError:
                pass

        if self._effect is not None:
            self._effect.setSource(QtCore.QUrl())
