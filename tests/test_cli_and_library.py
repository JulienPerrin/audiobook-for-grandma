import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import main
from src.Library import Library
from src.model.Book import Book


# ---------------------------------------------------------------------------
# Cas d'utilisation CLI (main.py)
# ---------------------------------------------------------------------------


def test_cli_higher_and_lower_volume_respect_bounds(db, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--higher"])
    main.execute_script(["--higher"])
    assert db.getVolume() == pytest.approx(0.55)

    db.setVolume(0.99)
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--higher"])
    main.execute_script(["--higher"])
    assert db.getVolume() == pytest.approx(1.0)

    db.setVolume(0.02)
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--lower"])
    main.execute_script(["--lower"])
    assert db.getVolume() == pytest.approx(0.0)


def test_cli_faster_and_slower_rate_respect_bounds(db, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--faster"])
    main.execute_script(["--faster"])
    assert db.getRate() == 210

    db.setRate(995)
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--faster"])
    main.execute_script(["--faster"])
    assert db.getRate() == 1000

    db.setRate(15)
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--slower"])
    main.execute_script(["--slower"])
    assert db.getRate() == 10


def test_cli_stop_and_skip(db, monkeypatch):
    b1 = Book("b1", "Titre", "Auteur", 10, "Project Gutenberg", "1", True)
    db.addBooks([b1])
    db.updateContinueReading(True, "b1")
    db.updateBookmark("b1", lastLineRead=5, numberOfLines=100)

    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--skip"])
    main.execute_script(["--skip"])
    assert db.isSkipped("b1")

    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--stop"])
    main.execute_script(["--stop"])
    assert bool(db.isContinueReading()) is False


def test_cli_stop_without_any_book_raises_value_error(db, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--stop"])
    with pytest.raises(ValueError):
        main.execute_script(["--stop"])


def test_cli_start_requires_language(db, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--start"])
    with pytest.raises(ValueError):
        main.execute_script(["--start"])


def test_cli_offline_downloads_gutenberg_and_gallica_for_fr_mocked(db, fake_tts, monkeypatch):
    downloaded_with = []

    monkeypatch.setattr("src.BookFinderGutenberg.BookFinderGutenberg.downloadBookList", lambda self: None)
    monkeypatch.setattr("src.BookFinderGallica.BookFinderGallica.downloadBookList", lambda self: None)
    monkeypatch.setattr(
        Library,
        "downloadBooksForAppToWorkOffline",
        lambda self, finder: downloaded_with.append(finder.publisher),
    )

    monkeypatch.setattr(sys, "argv", ["audiobook-for-grandma", "--offline", "--language", "fr"])
    main.execute_script(["--offline", "--language", "fr"])

    assert "Gutenberg_direct" in downloaded_with
    assert "Gallica_direct" in downloaded_with


def test_library_run_reads_and_stops_cleanly(tmp_path, db, fake_tts, monkeypatch):
    monkeypatch.setattr("src.BookFinderGutenberg.BookFinderGutenberg.downloadBookList", lambda self: None)

    book_dir = tmp_path / "out" / "gutenberg" / "lib_1"
    book_dir.mkdir(parents=True, exist_ok=True)
    (book_dir / "lib_1.txt").write_text(
        "*** START OF THIS PROJECT GUTENBERG EBOOK ***\nUne phrase de test.\n",
        encoding="utf-8",
    )
    book = Book("lib_1", "Livre Lib", "Auteur Lib", 10, "Project Gutenberg", "1", True)
    db.addBooks([book])

    # Arrêter après la lecture du premier livre pour ne pas boucler
    def stop_on_sentence(text):
        if "Une phrase de test" in text:
            db.updateContinueReading(False, "lib_1")

    fake_tts.on_say_hook = stop_on_sentence

    from src import project_root

    library = Library(
        configFile=f"{project_root.path()}/config.yaml",
        defaultRate=120,
        defaultVolume=0.5,
        voice="mb-fr4",
        language="fr",
    )
    library.run()

    assert any("Une phrase de test" in s for s in fake_tts.spoken)


# ---------------------------------------------------------------------------
# Tests de bugs / perfs identifiés (doivent échouer tant que non corrigés)
# ---------------------------------------------------------------------------


def test_cli_volume_command_does_not_import_heavy_modules(tmp_path):
    """Bug/perf identifié : --higher/--lower/--skip importe inutilement internetarchive, ebooklib, bs4 et pyttsx3 (très lent sur Raspberry Pi)."""
    repo_root = Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    existing_entries = [
        str((repo_root / p).resolve()) if not Path(p).is_absolute() else p
        for p in env.get("PYTHONPATH", "").split(os.pathsep)
        if p
    ]
    env["PYTHONPATH"] = os.pathsep.join([str(repo_root), *existing_entries])

    code = (
        "import sys, main; "
        "sys.argv = ['audiobook-for-grandma', '--higher']; "
        "main.execute_script(['--higher']); "
        "heavy = [m for m in ('internetarchive', 'ebooklib', 'bs4', 'pyttsx3') if m in sys.modules]; "
        "assert not heavy, f'Modules lourds importés inutilement: {heavy}'"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
