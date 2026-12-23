from src.model.Book import Book


def make_book(
    identifier,
    title="Titre",
    creator="Auteur",
    downloads=10,
    publisher="Project Gutenberg",
    volume="1",
    downloaded=True,
    subjects=None,
):
    return Book(
        identifier=identifier,
        title=title,
        creator=creator,
        downloads=downloads,
        publisher=publisher,
        volume=volume,
        downloaded=downloaded,
        subjects=subjects or [],
    )


# ---------------------------------------------------------------------------
# Cas d'utilisation nominaux
# ---------------------------------------------------------------------------


def test_default_volume_and_rate_and_updates(db):
    assert db.getVolume() == 0.5
    assert db.getRate() == 200

    db.setVolume(0.75)
    db.setRate(130)

    assert db.getVolume() == 0.75
    assert db.getRate() == 130


def test_add_books_and_list_all_is_idempotent(db):
    b1 = make_book("b1", title="Les Misérables", creator="Victor Hugo", subjects=["Roman", "Histoire"])
    db.addBooks([b1])
    db.addBooks([b1])  # ré-ajout ne doit pas créer de doublon

    books = db.listAllBooks()
    assert len(books) == 1
    assert books[0].identifier == "b1"
    assert books[0].title == "Les Misérables"


def test_bookmark_skip_and_finish_lifecycle(db):
    b1 = make_book("b1")
    db.addBooks([b1])
    db.updateContinueReading(True, "b1")

    assert db.getBookmark("b1") is None
    assert not db.isSkipped("b1")
    assert not db.isFinished("b1")

    db.updateBookmark("b1", lastLineRead=0, numberOfLines=100)
    assert db.getBookmark("b1") == 0

    db.updateBookmark("b1", lastLineRead=42)
    assert db.getBookmark("b1") == 42

    db.skip()
    assert db.isSkipped("b1")

    db.markFinished()
    assert db.isFinished("b1")


def test_continue_reading_and_last_book(db):
    b1 = make_book("b1", title="Germinal", creator="Émile Zola")
    db.addBooks([b1])

    assert db.lastBook() is None

    db.updateContinueReading(True, "b1")
    assert bool(db.isContinueReading()) is True
    assert db.lastBook().identifier == "b1"

    db.updateContinueReading(False, "b1")
    assert bool(db.isContinueReading()) is False


def test_recommendation_prefers_liked_author_then_liked_subject_and_avoids_disliked(db):
    books = [
        # Historique : aimé (lu > 95 %)
        make_book("a1", creator="Victor Hugo", downloads=10, subjects=["Aventure"]),
        # Historique : pas aimé (skippé < 5 %)
        make_book("b1", creator="Auteur Ennuyeux", downloads=500, subjects=["Droit"]),
        # Candidats non lus
        make_book("a2", creator="Victor Hugo", downloads=5, subjects=["Poésie"]),
        make_book("c1", creator="Alexandre Dumas", downloads=5, subjects=["Aventure"]),
        make_book("d1", creator="Inconnu", downloads=5, subjects=["Science"]),
        make_book("b2", creator="Auteur Ennuyeux", downloads=999, subjects=["Droit"]),
    ]
    db.addBooks(books)

    # a1 fini (> 95 %)
    db.updateBookmark("a1", lastLineRead=98, numberOfLines=100)
    db.updateContinueReading(True, "a1")
    db.markFinished()

    # b1 skippé tôt (< 5 %)
    db.updateBookmark("b1", lastLineRead=2, numberOfLines=100)
    db.updateContinueReading(True, "b1")
    db.skip()

    # 1er choix : même auteur aimé (score = +5)
    next_book = db.findNextBook()
    assert next_book.identifier == "a2"

    # On skippe a2 après 50 % (neutre) pour vérifier le 2e choix : même sujet aimé (score = +1)
    db.updateBookmark("a2", lastLineRead=50, numberOfLines=100)
    db.updateContinueReading(True, "a2")
    db.skip()

    next_book = db.findNextBook()
    assert next_book.identifier == "c1"


def test_recommendation_falls_back_to_downloads_without_history(db):
    db.addBooks([
        make_book("low", downloads=10, volume="1"),
        make_book("high", downloads=500, volume="1"),
    ])
    assert db.findNextBook().identifier == "high"


# ---------------------------------------------------------------------------
# Tests de bugs identifiés (doivent échouer tant que non corrigés)
# ---------------------------------------------------------------------------


def test_sqlite_uses_wal_journal_mode(db):
    """Bug identifié : sans mode WAL, les accès concurrents manette/lecteur risquent 'database is locked'."""
    mode = db.cursor.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
