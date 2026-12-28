import importlib.util
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


try:
    import uno
    import markdown_it
except ImportError:
    uno = None


@unittest.skipIf(uno is None, "LibreOffice Python and markdown-it-py are required.")
class MarkdownPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "writer-markdown" / "markdown_preview.py"
        spec = importlib.util.spec_from_file_location("markdown_preview", path)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def test_renders_commonmark_without_raw_html_or_embedded_images(self):
        result = self.module.html_for_markdown(
            "# Title\n\n**bold** and *italic* [link](https://example.com)\n\n"
            "- item\n\n<script>alert(1)</script>\n\n![alt](https://example.com/image.png)"
        )
        self.assertIn("<h1>Title</h1>", result)
        self.assertIn("<strong>bold</strong>", result)
        self.assertIn("<em>italic</em>", result)
        self.assertIn('<a href="https://example.com">link</a>', result)
        self.assertIn("<li>item</li>", result)
        self.assertNotIn("<script>", result)
        self.assertNotIn("<img", result)

    def test_detects_live_markdown_syntax(self):
        self.assertTrue(self.module.looks_like_markdown("# Başlık"))
        self.assertTrue(self.module.looks_like_markdown("**kalın**"))
        self.assertTrue(self.module.looks_like_markdown("- öğe"))
        self.assertFalse(self.module.looks_like_markdown("Düz metin"))

    def test_keeps_markdown_source_per_paragraph(self):
        self.assertEqual(
            self.module.split_markdown_blocks(
                "# Deneme\n\nİkinci satır\n\n- öğe"
            ),
            ["# Deneme", "İkinci satır", "- öğe"],
        )

    def test_live_session_switches_between_source_and_wysiwyg(self):
        context = Mock()
        context.ServiceManager.createInstanceWithContext.return_value = Mock()
        source = Mock()
        source.getText.return_value.getString.return_value = "# Başlık"
        session = self.module.LiveMarkdownSession(context, source)

        with patch.object(session, "_render") as render:
            session.enter_source_mode()
            self.assertTrue(session._source_mode)
            source.getText.return_value.setString.assert_called_once_with("# Başlık")

            source.getText.return_value.getString.return_value = "# Yeni Başlık"
            session.enter_wysiwyg_mode()
            self.assertFalse(session._source_mode)
            render.assert_called_once()

    def test_plain_heading_edit_does_not_rerender_or_downgrade(self):
        context = Mock()
        context.ServiceManager.createInstanceWithContext.return_value = Mock()
        source = Mock()
        source.getText.return_value.getString.return_value = "Denemeler"
        session = self.module.LiveMarkdownSession(context, source)
        session._generation = 1
        session._paragraphs = Mock(return_value=[])

        with patch.object(session, "_render") as render:
            session.notify(1)

        render.assert_not_called()
        self.assertEqual(session._markdown_text, "")

    def test_writer_heading_is_read_directly_as_markdown(self):
        document = Mock()
        with patch.object(
            self.module, "markdown_for_writer", return_value="# Denemeler"
        ) as convert:
            result = self.module.markitdown_markdown(document)

        convert.assert_called_once_with(document, warnings=[])
        self.assertEqual(result, "# Denemeler")

    def test_cancelled_and_stopped_generations_are_not_rendered(self):
        context = Mock()
        source = Mock()
        status = Mock()
        session = self.module.PreviewSession(context, source, status)
        session._preview = Mock()
        session._preview.isModified.return_value = False
        with patch.object(self.module.threading, "Timer") as timer, \
             patch.object(session, "_render") as render:
            session._document_modified("source")
            session._document_modified("source")
            timer.return_value.cancel.assert_called_once()
            session.notify(1)
            render.assert_not_called()
            session.notify(2)
            render.assert_called_once()
            session.stop()
            session.notify(2)
            render.assert_called_once()

    def test_writer_paragraph_formatting_converts_back_to_markdown(self):
        enum = self.module.uno.Enum

        class Enumeration:
            def __init__(self, items):
                self._items = iter(items)

            def hasMoreElements(self):
                if not hasattr(self, "_next"):
                    self._next = next(self._items, None)
                return self._next is not None

            def nextElement(self):
                value = self._next
                del self._next
                return value

        class Portion:
            def __init__(self, text, **properties):
                self._text = text
                self.CharWeight = 100.0
                self.CharPosture = enum("com.sun.star.awt.FontSlant", "NONE")
                self.CharFontName = "Liberation Serif"
                self.HyperLinkURL = ""
                self.__dict__.update(properties)
                self._direct = set(properties)

            def getString(self):
                return self._text

            def getPropertyState(self, name):
                state = "DIRECT_VALUE" if name in self._direct else "DEFAULT_VALUE"
                return enum("com.sun.star.beans.PropertyState", state)

        class Paragraph:
            def __init__(self, style, text, portions=None, **properties):
                self.ParaStyleName = style
                self.NumberingLevel = -1
                self.NumberingStyleName = ""
                self.NumberingIsNumber = False
                self._text = text
                self._portions = portions or [Portion(text)]
                self.__dict__.update(properties)

            def createEnumeration(self):
                return Enumeration(self._portions)

            def getString(self):
                return self._text

        class Document:
            def __init__(self, paragraphs):
                self._paragraphs = paragraphs

            def getText(self):
                return self

            def createEnumeration(self):
                return Enumeration(self._paragraphs)

        paragraphs = [
            Paragraph("Heading 2", "Ölçümler"),
            Paragraph("Text Body", "Kalın ve italik", [
                Portion("Kalın", CharWeight=150.0),
                Portion(" ve "),
                Portion("italik", CharPosture=enum(
                    "com.sun.star.awt.FontSlant", "ITALIC"
                )),
            ]),
            Paragraph("List", "Öğe", NumberingLevel=0,
                      NumberingStyleName="Numbering 1", NumberingIsNumber=False),
            Paragraph("Title", "Özel başlık"),
        ]

        warnings = []
        result = self.module.markdown_for_writer(Document(paragraphs), warnings=warnings)

        self.assertEqual(
            result,
            "## Ölçümler\n\n**Kalın** ve *italik*\n\n- Öğe\n\n"
            "<Markdown Exception> Özel başlık",
        )
        self.assertEqual(
            warnings, ["4: Markdown'a çevrilemeyen paragraf stili: Title."]
        )

    def test_unrepresentable_writer_formatting_gets_exception_marker(self):
        enum = self.module.uno.Enum

        class PropertyInfo:
            def getProperties(self):
                return [SimpleNamespace(Name="CharUnderline")]

        class Portion:
            CharUnderline = 1
            CharWeight = 100.0
            CharPosture = enum("com.sun.star.awt.FontSlant", "NONE")
            CharFontName = "Liberation Serif"
            HyperLinkURL = ""

            def getString(self):
                return "underlined"

            def getPropertySetInfo(self):
                return PropertyInfo()

            def getPropertyState(self, name):
                return enum("com.sun.star.beans.PropertyState", "DIRECT_VALUE")

        class Enumeration:
            def __init__(self, values):
                self._values = iter(values)

            def hasMoreElements(self):
                if not hasattr(self, "_next"):
                    self._next = next(self._values, None)
                return self._next is not None

            def nextElement(self):
                value = self._next
                del self._next
                return value

        class Paragraph:
            ParaStyleName = "Text body"
            NumberingLevel = -1
            NumberingStyleName = ""
            NumberingIsNumber = False

            def createEnumeration(self):
                return Enumeration([Portion()])

            def getString(self):
                return "underlined"

        class Document:
            def getText(self):
                return self

            def createEnumeration(self):
                return Enumeration([Paragraph()])

        warnings = []
        self.assertEqual(
            self.module.markdown_for_writer(Document(), warnings=warnings),
            "<Markdown Exception> underlined",
        )
        self.assertEqual(
            warnings, ["1: Markdown'a çevrilemeyen metin biçimi veya nesnesi."]
        )

    def test_preview_conversion_logs_only_generated_warnings(self):
        log = Mock()
        session = self.module.PreviewSession(Mock(), Mock(), Mock(), log=log)
        session._preview = Mock()

        def convert(document, paragraph_baseline, character_baseline, warnings):
            warnings.append("2: Markdown'a çevrilemeyen paragraf biçimi.")
            return "<Markdown Exception> metin"

        with patch.object(self.module, "markdown_for_writer", side_effect=convert):
            session._write_preview_to_source()

        session._source.getText.return_value.setString.assert_called_once_with(
            "<Markdown Exception> metin"
        )
        log.assert_called_once_with(
            "<Markdown Exception> 2: Markdown'a çevrilemeyen paragraf biçimi."
        )

    def test_new_hyperlinks_are_not_mistaken_for_unsupported_formatting(self):
        enum = self.module.uno.Enum

        class PropertyInfo:
            def getProperties(self):
                return [
                    SimpleNamespace(Name="CharUnderline"),
                    SimpleNamespace(Name="CharColor"),
                    SimpleNamespace(Name="CharWeight"),
                    SimpleNamespace(Name="CharPosture"),
                    SimpleNamespace(Name="CharFontName"),
                ]

        class Portion:
            CharUnderline = 1
            CharColor = 128
            CharWeight = 100.0
            CharPosture = enum("com.sun.star.awt.FontSlant", "NONE")
            CharFontName = "Liberation Serif"
            CharStyleName = "Internet link"
            HyperLinkURL = "https://example.com/"

            def getString(self):
                return "Link"

            def getPropertySetInfo(self):
                return PropertyInfo()

            def getPropertyState(self, name):
                return enum("com.sun.star.beans.PropertyState", "DEFAULT_VALUE")

        class Enumeration:
            def __init__(self, values):
                self._values = iter(values)

            def hasMoreElements(self):
                if not hasattr(self, "_next"):
                    self._next = next(self._values, None)
                return self._next is not None

            def nextElement(self):
                value = self._next
                del self._next
                return value

        class Paragraph:
            ParaStyleName = "Text body"

            def createEnumeration(self):
                return Enumeration([Portion()])

        paragraph = Paragraph()

        self.assertEqual(
            self.module._inline_markdown(
                paragraph, {(paragraph.ParaStyleName, "Internet link", True): {}}
            ),
            "[Link](https://example.com/)",
        )

    def test_conflicting_changes_wait_for_explicit_direction(self):
        session = self.module.PreviewSession(Mock(), Mock(), Mock())
        session._generation = 3
        session._pending_directions = {"source", "preview"}

        session.notify(3)

        self.assertTrue(session._conflicted)
        session._status.assert_called_once()
        self.assertIn("Çakışma", session._status.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
