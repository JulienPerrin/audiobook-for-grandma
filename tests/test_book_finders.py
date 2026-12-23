import os
from unittest.mock import MagicMock

from ebooklib import epub

from src.BookFinderGallica import BookFinderGallica
from src.BookFinderGutenberg import BookFinderGutenberg
from src.model.Book import Book


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, content=b""):
        self.status_code = status_code
        self._json = json_data
        self.content = content

    def json(self):
        return self._json


def build_minimal_epub_bytes(title="Roman Test", subjects=("Roman",), body_html="<p>Bonjour le monde.</p><p>12</p><p>Deuxième paragraphe.</p>"):
    """Crée un vrai fichier EPUB minimal en mémoire (sans réseau)."""
    book = epub.EpubBook()
    book.set_identifier("id123456")
    book.set_title(title)
    book.set_language("fr")
    for s in subjects:
        book.add_metadata("DC", "subject", s)

    chapter = epub.EpubHtml(title="Chapitre 1", file_name="chap_01.xhtml", lang="fr")
    chapter.content = f"<html><body>{body_html}</body></html>"
    book.add_item(chapter)
    book.spine = ["nav", chapter]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    return book


# ---------------------------------------------------------------------------
# Cas d'utilisation nominaux (100 % mockés, aucun appel réseau réel)
# ---------------------------------------------------------------------------


def test_gutenberg_download_book_list_mocked_with_pagination(db, monkeypatch):
    monkeypatch.setattr(db, "isBookListDownloaded", lambda: True)
    page1 = FakeResponse(
        200,
        json_data={
            "items": [
                {
                    "identifier": "gut_1",
                    "title": "Candide",
                    "creator": "Voltaire",
                    "downloads": 120,
                    "publisher": "Project Gutenberg",
                    "subject": ["Philosophie"],
                }
            ],
            "cursor": "next_cursor_token",
        },
    )
    page2 = FakeResponse(
        200,
        json_data={
            "items": [
                {
                    "identifier": "gut_2",
                    "title": "Zadig",
                    "creator": "Voltaire",
                    "downloads": 80,
                    "publisher": "Project Gutenberg",
                    "subject": ["Conte"],
                }
            ],
            "cursor": None,
        },
    )

    calls = []

    def fake_get(url, params=None):
        calls.append((url, params))
        return page1 if not params or "cursor" not in params else page2

    monkeypatch.setattr("src.BookFinderGutenberg.requests.get", fake_get)

    finder = BookFinderGutenberg(db, language="fr")
    finder.downloadBookList()
    books = db.listAllBooks()

    assert len(calls) == 2
    assert calls[1][1]["cursor"] == "next_cursor_token"
    assert {b.identifier for b in books} == {"gut_1", "gut_2"}
    assert finder.publisher == "Gutenberg_direct"


def test_gutenberg_download_book_mocked(tmp_path, db, monkeypatch):
    # Empêcher downloadBookList() de se déclencher dans __init__
    monkeypatch.setattr(db, "isBookListDownloaded", lambda: True)

    book = Book(
        identifier="gut_dl",
        title="Le Horla",
        creator="Maupassant",
        downloads=50,
        publisher="Project Gutenberg",
        volume="1",
        downloaded=False,
    )
    db.addBooks([book])

    def fake_ia_download(identifier, destdir, **kwargs):
        target = tmp_path / destdir / identifier
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{identifier}.txt").write_text("Contenu du Horla.", encoding="utf-8")

    monkeypatch.setattr("src.BookFinderGutenberg.download", fake_ia_download)

    finder = BookFinderGutenberg(db, language="fr")
    finder.downloadBook(book)

    assert book.downloaded is True
    assert hasattr(book, "pathOfFileToRead")
    assert book.pathOfFileToRead.endswith("gut_dl.txt")
    assert db.listAllBooks()[0].downloaded == 1


def test_find_book_resumes_unfinished_and_skips_to_next(tmp_path, db, monkeypatch):
    monkeypatch.setattr(db, "isBookListDownloaded", lambda: True)

    b1 = Book("b1", "Livre 1", "Auteur 1", 100, "Project Gutenberg", "1", True)
    b2 = Book("b2", "Livre 2", "Auteur 2", 50, "Project Gutenberg", "1", True)
    db.addBooks([b1, b2])
    db.updateContinueReading(True, "b1")
    db.updateBookmark("b1", lastLineRead=10, numberOfLines=100)

    finder = BookFinderGutenberg(db, language="fr")

    # Livre non fini ni skippé -> doit reprendre b1
    assert finder.findBook().identifier == "b1"

    # Une fois b1 skippé -> doit passer à b2
    db.skip()
    assert finder.findBook().identifier == "b2"


def test_gallica_epub_to_txt_extracts_paragraphs_and_subjects(tmp_path, db, monkeypatch):
    monkeypatch.setattr(db, "isBookListDownloaded", lambda: True)
    monkeypatch.setattr(db, "isBookListDownloadedForPublisher", lambda p: True)

    epub_dir = tmp_path / "out" / "gallica" / "gal_1"
    epub_dir.mkdir(parents=True, exist_ok=True)
    epub_path = epub_dir / "gal_1.epub"

    epub_book = build_minimal_epub_bytes(
        title="Roman Gallica",
        subjects=("Littérature française",),
        body_html="<p>Premier paragraphe.</p><p>42</p><p>Second paragraphe.</p>",
    )
    epub.write_epub(str(epub_path), epub_book)

    book = Book("gal_1", "Roman Gallica", "Auteur", 20, "Gallica_direct", "", True)
    finder = BookFinderGallica(db, language="fr")
    finder.epubToTxt(book, str(epub_dir), str(epub_path))

    txt_content = (epub_dir / "gal_1.txt").read_text(encoding="utf-8")
    assert "Premier paragraphe." in txt_content
    assert "Second paragraphe." in txt_content
    assert "\n42\n" not in txt_content
    assert "Littérature française" in book.subjects


# ---------------------------------------------------------------------------
# Tests de bugs identifiés (doivent échouer tant que non corrigés)
# ---------------------------------------------------------------------------


def test_gutenberg_init_does_not_download_book_list_twice(db, monkeypatch):
    """Bug identifié : BookFinder.__init__ et BookFinderGutenberg.__init__ appellent tous les deux downloadBookList()."""
    calls = []

    def fake_get(url, params=None):
        calls.append(url)
        return FakeResponse(200, json_data={"items": [], "cursor": None})

    monkeypatch.setattr("src.BookFinderGutenberg.requests.get", fake_get)

    BookFinderGutenberg(db, language="fr")

    assert len(calls) == 1, f"downloadBookList() a été appelé {len(calls)} fois au lieu d'une seule."


def test_gallica_pagination_compares_integers_not_strings(db, monkeypatch):
    """Bug identifié : startIndex + itemsPerPage <= totalResults compare des str ('1' + '5' = '15' > '12')."""
    monkeypatch.setattr(db, "isBookListDownloaded", lambda: True)
    monkeypatch.setattr(db, "isBookListDownloadedForPublisher", lambda p: False)

    def make_feed(start_index, items_per_page, total_results, next_href):
        return f"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom"
              xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
            <link rel="next" href="{next_href}"/>
            <opensearch:totalResults>{total_results}</opensearch:totalResults>
            <opensearch:itemsPerPage>{items_per_page}</opensearch:itemsPerPage>
            <opensearch:startIndex>{start_index}</opensearch:startIndex>
        </feed>""".encode("utf-8")

    calls = []

    def fake_get(url, params=None):
        calls.append(url)
        if len(calls) == 1:
            # 1 + 5 = 6 <= 12 (doit continuer), mais en str "15" <= "12" est False !
            return FakeResponse(200, content=make_feed(1, 5, 12, "https://gallica.fake/page2"))
        return FakeResponse(200, content=make_feed(11, 5, 12, "https://gallica.fake/page3"))

    monkeypatch.setattr("src.BookFinderGallica.requests.get", fake_get)

    BookFinderGallica(db, language="fr")

    assert len(calls) == 2, f"La page 2 aurait dû être téléchargée (1 + 5 <= 12), mais {len(calls)} appel(s) effectué(s)."


def test_gallica_download_book_uses_octal_permissions_not_decimal_777(tmp_path, db, monkeypatch):
    """Bug identifié : os.makedirs(..., 777) passe 777 en décimal (0o1411) au lieu d'octal 0o777."""
    monkeypatch.setattr(db, "isBookListDownloaded", lambda: True)
    monkeypatch.setattr(db, "isBookListDownloadedForPublisher", lambda p: True)

    real_makedirs = os.makedirs
    recorded_modes = []

    def spy_makedirs(name, mode=0o777, exist_ok=False):
        recorded_modes.append(mode)
        return real_makedirs(name, mode=0o755, exist_ok=exist_ok)

    monkeypatch.setattr("src.BookFinderGallica.os.makedirs", spy_makedirs)
    monkeypatch.setattr("src.BookFinderGallica.requests.get", lambda url: FakeResponse(200, content=b"not-an-epub"))

    book = Book("gal_perm", "Test", "Auteur", 20, "Gallica_direct", "", True, href="https://gallica.fake/gal_perm.epub")
    finder = BookFinderGallica(db, language="fr")
    finder.downloadBook(book)

    assert recorded_modes, "os.makedirs aurait dû être appelé"
    assert all(m != 777 for m in recorded_modes), f"Mode décimal 777 détecté au lieu d'octal 0o777 : {recorded_modes}"
