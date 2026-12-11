import asyncio
import tempfile
from pathlib import Path

import edge_tts
import speech_recognition as sr

_recognizer = sr.Recognizer()
_microphone = None


def _get_mic():
    global _microphone
    if _microphone is None:
        try:
            _microphone = sr.Microphone()
        except (OSError, AttributeError):
            pass
    return _microphone


async def _speak_async(text, voice="es-MX-DaliaNeural"):
    communicate = edge_tts.Communicate(text, voice)
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        tmp_path = f.name
    await communicate.save(tmp_path)
    return tmp_path


def speak(text, voice="es-MX-DaliaNeural"):
    if not text or not text.strip():
        return
    path = None
    try:
        path = asyncio.run(_speak_async(text, voice))
        _play_audio(path)
    except Exception:
        pass
    finally:
        if path:
            try:
                Path(path).unlink()
            except OSError:
                pass


def _play_audio(path):
    # edge-tts genera mp3 a 24000 Hz mono. El mixer debe inicializarse a esa
    # misma frecuencia, si no SDL_mixer reproduce lento y grave.
    import pygame
    try:
        pygame.mixer.init(frequency=24000, size=-16, channels=1)
        pygame.mixer.music.set_volume(1.0)
        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(50)
        pygame.mixer.music.stop()
        pygame.mixer.quit()
    except pygame.error:
        try:
            pygame.mixer.quit()
        except Exception:
            pass


def listen(timeout=5, phrase_limit=10):
    mic = _get_mic()
    if mic is None:
        return ""
    try:
        with mic as source:
            _recognizer.adjust_for_ambient_noise(source, duration=0.5)
        audio = _recognizer.listen(mic, timeout=timeout, phrase_time_limit=phrase_limit)
        text = _recognizer.recognize_google(audio, language="es-MX")
        return text
    except sr.WaitTimeoutError:
        return ""
    except sr.UnknownValueError:
        return ""
    except sr.RequestError:
        return ""
