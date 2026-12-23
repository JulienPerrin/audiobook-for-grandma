import pytest
import pyttsx3

from src.DB import DB


class FakeTTSEngine:
    """Mock de pyttsx3.Engine pour tester sans matériel audio."""

    def __init__(self):
        self.spoken = []
        self.pending = []
        self.properties = {
            "volume": 0.5,
            "rate": 200,
            "voice": "mb-fr4",
            "voices": [],
        }
        self.callbacks = {}
        self.on_say_hook = None

    def setProperty(self, name, value):
        self.properties[name] = value

    def getProperty(self, name):
        return self.properties.get(name)

    def connect(self, topic, cb):
        self.callbacks[topic] = cb

    def say(self, text):
        self.pending.append(text)
        if self.on_say_hook:
            self.on_say_hook(text)

    def runAndWait(self):
        self.spoken.extend(self.pending)
        self.pending.clear()


@pytest.fixture
def isolated_workdir(tmp_path, monkeypatch):
    """Isole chaque test dans un répertoire temporaire (afg.db et out/ propres)."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def db(isolated_workdir):
    """Retourne une base SQLite fraîche dans le répertoire temporaire."""
    database = DB()
    yield database
    if database.connexion:
        database.connexion.close()
        database.connexion = None


@pytest.fixture
def fake_tts(monkeypatch):
    """Mock pyttsx3.init() et retourne l'instance FakeTTSEngine."""
    engine = FakeTTSEngine()
    monkeypatch.setattr(pyttsx3, "init", lambda: engine)
    return engine
