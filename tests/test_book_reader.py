from pathlib import Path

from src.BookReader import BookReader
from src.model.Book import Book


def create_book_file(tmp_path: Path, identifier: str, content: str, encoding: str = "utf-8", publisher: str = "Project Gutenberg"):
    folder_name = "gallica" if publisher == "Gallica_direct" else "gutenberg"
    book_dir = tmp_path / "out" / folder_name / identifier
    book_dir.mkdir(parents=True, exist_ok=True)
    file_path = book_dir / f"{identifier}.txt"
    file_path.write_text(content, encoding=encoding)
    return Book(
        identifier=identifier,
        title="Mon Livre",
        creator="Mon Auteur",
        downloads=10,
        publisher=publisher,
        volume="1",
        downloaded=True,
    )


# ---------------------------------------------------------------------------
# Cas d'utilisation nominaux
# ---------------------------------------------------------------------------


def test_read_book_announces_title_creator_and_marks_finished(tmp_path, db, fake_tts):
    content = (
        "En-tête Gutenberg\n"
        "*** START OF THIS PROJECT GUTENBERG EBOOK ***\n"
        "Première phrase du livre.\n"
        "Deuxième phrase du livre.\n"
    )
    book = create_book_file(tmp_path, "book1", content)
    db.addBooks([book])

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.6, voice="mb-fr4")
    reader.readBook(book)

    assert "Mon Livre" in fake_tts.spoken
    assert "Mon Auteur" in fake_tts.spoken
    assert any("Première phrase du livre" in s for s in fake_tts.spoken)
    assert any("Deuxième phrase du livre" in s for s in fake_tts.spoken)
    assert db.isFinished("book1")


def test_read_book_stops_when_continue_reading_becomes_false(tmp_path, db, fake_tts):
    lines = ["*** START OF THIS PROJECT GUTENBERG EBOOK ***"] + [
        f"Phrase numéro {i}." for i in range(1, 20)
    ]
    book = create_book_file(tmp_path, "book_stop", "\n".join(lines) + "\n")
    db.addBooks([book])

    def stop_on_third_sentence(text):
        if "Phrase numéro 3" in text:
            db.updateContinueReading(False, "book_stop")

    fake_tts.on_say_hook = stop_on_third_sentence

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    assert not db.isFinished("book_stop")
    assert not any("Phrase numéro 10" in s for s in fake_tts.spoken)


def test_read_book_stops_when_book_is_skipped(tmp_path, db, fake_tts):
    lines = ["*** START OF THIS PROJECT GUTENBERG EBOOK ***"] + [
        f"Phrase numéro {i}." for i in range(1, 20)
    ]
    book = create_book_file(tmp_path, "book_skip", "\n".join(lines) + "\n")
    db.addBooks([book])

    def skip_on_second_sentence(text):
        if "Phrase numéro 2" in text:
            db.skip()

    fake_tts.on_say_hook = skip_on_second_sentence

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    assert db.isSkipped("book_skip")
    assert not db.isFinished("book_skip")
    assert not any("Phrase numéro 10" in s for s in fake_tts.spoken)


def test_read_book_updates_volume_and_rate_dynamically(tmp_path, db, fake_tts):
    content = (
        "*** START OF THIS PROJECT GUTENBERG EBOOK ***\n"
        "Première phrase.\n"
        "Deuxième phrase.\n"
    )
    book = create_book_file(tmp_path, "book_dyn", content)
    db.addBooks([book])

    def change_settings_mid_read(text):
        if "Première phrase" in text:
            db.setVolume(0.9)
            db.setRate(180)

    fake_tts.on_say_hook = change_settings_mid_read

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    assert fake_tts.properties["volume"] == 0.9
    assert fake_tts.properties["rate"] == 180


def test_detect_file_encoding_iso_8859_1(tmp_path, db, fake_tts):
    content = (
        "*** START OF THIS PROJECT GUTENBERG EBOOK ***\n"
        "L'été à côté du château où naît l'élève français.\n" * 5
    )
    book = create_book_file(tmp_path, "book_latin1", content, encoding="iso-8859-1")
    db.addBooks([book])

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    assert book.encoding is not None
    assert any("château" in s for s in fake_tts.spoken)


def test_resume_from_bookmark_rewinds_a_few_lines(tmp_path, db, fake_tts):
    lines = [f"Ligne {i}." for i in range(1, 35)]
    book = create_book_file(tmp_path, "book_resume", "\n".join(lines) + "\n")
    db.addBooks([book])
    # Marque-page déjà au-delà de la ligne 20 -> ne doit pas relire les lignes 1..15
    db.updateBookmark("book_resume", lastLineRead=25, numberOfLines=34)

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    spoken_text = " ".join(fake_tts.spoken)
    assert "Ligne 1." not in spoken_text
    assert "Ligne 25." in spoken_text


# ---------------------------------------------------------------------------
# Tests de bugs identifiés (doivent échouer tant que non corrigés)
# ---------------------------------------------------------------------------


def test_bookmark_advances_as_lines_are_read(tmp_path, db, fake_tts):
    """Bug identifié : lineNumber n'est pas incrémenté dans la boucle while de readBook()."""
    lines = ["*** START OF THIS PROJECT GUTENBERG EBOOK ***"] + [
        f"Phrase numéro {i}." for i in range(1, 25)
    ]
    book = create_book_file(tmp_path, "book_bm", "\n".join(lines) + "\n")
    db.addBooks([book])

    def stop_at_line_15(text):
        if "Phrase numéro 15" in text:
            db.updateContinueReading(False, "book_bm")

    fake_tts.on_say_hook = stop_at_line_15

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    saved_line = db.getBookmark("book_bm")
    assert saved_line >= 15, f"Le marque-page aurait dû avancer au moins à la ligne 15, mais vaut {saved_line}"


def test_book_without_gutenberg_header_is_read_completely(tmp_path, db, fake_tts):
    """Bug identifié : hasGutenbergIntro() a une condition inversée et saute tout le livre s'il n'y a pas d'en-tête Gutenberg (ex. Gallica)."""
    content = (
        "Chapitre premier.\n"
        "Il était une fois dans un petit village.\n"
        "Fin du chapitre.\n"
    )
    book = create_book_file(tmp_path, "gallica1", content, publisher="Gallica_direct")
    db.addBooks([book])

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    spoken_text = " ".join(fake_tts.spoken)
    assert "Il était une fois dans un petit village" in spoken_text


def test_new_gutenberg_header_the_project_gutenberg_is_skipped_properly(tmp_path, db, fake_tts):
    """Bug identifié : skipGutenbergIntro() ne reconnaît que 'THIS PROJECT GUTENBERG' et pas 'THE PROJECT GUTENBERG'."""
    content = (
        "The Project Gutenberg eBook of Exemple\n"
        "*** START OF THE PROJECT GUTENBERG EBOOK EXEMPLE ***\n"
        "Voici le vrai début du roman.\n"
    )
    book = create_book_file(tmp_path, "gutenberg_new", content)
    db.addBooks([book])

    reader = BookReader(db=db, defaultRate=120, defaultVolume=0.5, voice="mb-fr4")
    reader.readBook(book)

    spoken_text = " ".join(fake_tts.spoken)
    assert "Voici le vrai début du roman" in spoken_text
    assert "The Project Gutenberg eBook" not in spoken_text
