import logging
import os
import re
import tempfile
import threading

import uno
import unohelper
from com.sun.star.awt import XCallback
from com.sun.star.document import XEventListener
from com.sun.star.lang import DisposedException
from com.sun.star.util import XModifyListener


LOG = logging.getLogger(__name__)


def looks_like_markdown(text):
    patterns = (
        r"(?m)^#{1,6}\s",
        r"(?m)^>\s",
        r"(?m)^[-*+]\s",
        r"(?m)^\s*\d+[.)]\s",
        r"\*\*[^*\n]+\*\*",
        r"(?<!\*)_[^_\n]+_(?!\*)",
        r"`[^`\n]+`",
        r"\[[^\]\n]+\]\([^)]+\)",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def split_markdown_blocks(text):
    blocks = re.split(r"\n\s*\n", text)
    return [block.strip() for block in blocks if block.strip()]


def markitdown_markdown(document):
    """Create Markdown from Writer's actual paragraph and character styles."""
    warnings = []
    return markdown_for_writer(document, warnings=warnings)


def _escape_markdown_text(text):
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", text)


def _character_key(paragraph, portion):
    return (
        getattr(paragraph, "ParaStyleName", ""),
        getattr(portion, "CharStyleName", ""),
        bool(getattr(portion, "HyperLinkURL", "")),
    )


def _has_unsupported_character_formatting(paragraph, portion, baseline=None):
    get_state = getattr(portion, "getPropertyState", None)
    get_info = getattr(portion, "getPropertySetInfo", None)
    if get_state is None or get_info is None:
        return False
    char_style = getattr(portion, "CharStyleName", "")
    known_styles = {
        "strong emphasis", "emphasis", "source text",
        "internet link", "visited internet link",
    }
    if char_style and char_style.lower() not in known_styles:
        return True
    expected = (baseline or {}).get(_character_key(paragraph, portion), {})
    none = uno.Enum("com.sun.star.awt.FontSlant", "NONE")
    italic = uno.Enum("com.sun.star.awt.FontSlant", "ITALIC")
    for prop in get_info().getProperties():
        name = prop.Name
        if not name.startswith("Char"):
            continue
        value = getattr(portion, name)
        if name.endswith("ComplexColor"):
            continue
        if name == "CharWeight" and value != 100.0 and value < 150.0:
            return True
        if name == "CharPosture" and value not in (none, italic):
            return True
        if baseline is not None:
            if name in {"CharWeight", "CharPosture", "CharFontName", "CharStyleName"}:
                continue
            if name in expected and value != expected[name]:
                return True
            if (name not in expected and get_state(name) == uno.Enum(
                    "com.sun.star.beans.PropertyState", "DIRECT_VALUE")):
                return True
            continue
        if get_state(name) != uno.Enum(
            "com.sun.star.beans.PropertyState", "DIRECT_VALUE"
        ):
            continue
        if name == "CharWeight" and (value == 100.0 or value >= 150.0):
            continue
        if name == "CharPosture" and value in (none, italic):
            continue
        if name == "CharFontName":
            font_name = value.lower()
            if "mono" in font_name or "courier" in font_name:
                continue
        if name == "CharStyleName" and value in (
            "Strong Emphasis", "Emphasis", "Source Text",
            "Internet Link", "Visited Internet Link",
        ):
            continue
        return True
    return False


def _paragraph_key(paragraph):
    return (
        getattr(paragraph, "ParaStyleName", ""),
        getattr(paragraph, "NumberingLevel", -1),
        getattr(paragraph, "NumberingIsNumber", False),
    )


def _has_unsupported_paragraph_formatting(paragraph, baseline=None):
    get_state = getattr(paragraph, "getPropertyState", None)
    get_info = getattr(paragraph, "getPropertySetInfo", None)
    if get_state is None or get_info is None:
        return False
    expected = (baseline or {}).get(_paragraph_key(paragraph), {})
    supported = {
        "ParaStyleName",
        "ParaConditionalStyleName",
        "NumberingLevel",
        "NumberingStyleName",
        "NumberingIsNumber",
    }
    for prop in get_info().getProperties():
        name = prop.Name
        if not name.startswith("Para") or name in supported:
            continue
        if get_state(name) == uno.Enum(
            "com.sun.star.beans.PropertyState", "DIRECT_VALUE"
        ):
            if name not in expected or getattr(paragraph, name) != expected[name]:
                return True
    return False


def _inline_markdown(paragraph, character_baseline=None, warnings=None):
    fragments = []
    is_heading = bool(re.fullmatch(
        r"Heading [1-6]", getattr(paragraph, "ParaStyleName", "")
    ))
    portions = paragraph.createEnumeration()
    while portions.hasMoreElements():
        portion = portions.nextElement()
        text = portion.getString()
        portion_type = getattr(portion, "TextPortionType", "Text")
        if not text:
            if portion_type != "Text":
                fragments.append("<Markdown Exception>")
                if warnings is not None:
                    warnings.append("Markdown'a çevrilemeyen metin nesnesi.")
            continue
        is_exception = (
            portion_type != "Text"
            or _has_unsupported_character_formatting(
                paragraph, portion, character_baseline
            )
        )
        font_name = getattr(portion, "CharFontName", "")
        is_code = "mono" in font_name.lower() or "courier" in font_name.lower()
        if is_code:
            fence = "`" * (max((len(run) for run in re.findall(r"`+", text)), default=0) + 1)
            rendered = "{}{}{}".format(fence, text, fence)
        else:
            rendered = _escape_markdown_text(text)
            url = getattr(portion, "HyperLinkURL", "")
            if url:
                url = url.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                rendered = "[{}]({})".format(rendered, url)
            char_style = getattr(portion, "CharStyleName", "")
            if (getattr(portion, "CharWeight", 100.0) >= 150.0
                    and (char_style == "Strong Emphasis" or not is_heading)):
                rendered = "**{}**".format(rendered)
            posture = getattr(portion, "CharPosture", uno.Enum(
                "com.sun.star.awt.FontSlant", "NONE"
            ))
            if posture != uno.Enum("com.sun.star.awt.FontSlant", "NONE"):
                rendered = "*{}*".format(rendered)
        if is_exception:
            rendered = "<Markdown Exception> " + rendered
            if warnings is not None:
                warnings.append("Markdown'a çevrilemeyen metin biçimi veya nesnesi.")
        fragments.append(rendered)
    return "".join(fragments)


def markdown_for_writer(
    document, paragraph_baseline=None, character_baseline=None, warnings=None
):
    paragraphs = document.getText().createEnumeration()
    blocks = []
    in_code = False
    block_number = 0
    while paragraphs.hasMoreElements():
        block_number += 1
        block_warnings = []
        paragraph = paragraphs.nextElement()
        if (not hasattr(paragraph, "createEnumeration")
                or not hasattr(paragraph, "getString")):
            blocks.append("<Markdown Exception> [Writer nesnesi Markdown'a çevrilemedi]")
            if warnings is not None:
                warnings.append("{}: Markdown'a çevrilemeyen Writer nesnesi.".format(block_number))
            continue
        supports = getattr(paragraph, "supportsService", None)
        if (supports is not None
                and supports("com.sun.star.text.TextTable")):
            blocks.append("<Markdown Exception> [Writer tablosu]")
            if warnings is not None:
                warnings.append("{}: Markdown'a çevrilemeyen Writer tablosu.".format(block_number))
            continue
        text = _inline_markdown(paragraph, character_baseline, block_warnings)
        style = getattr(paragraph, "ParaStyleName", "")
        if style == "Preformatted Text":
            if _has_unsupported_paragraph_formatting(paragraph, paragraph_baseline):
                block_warnings.append("Markdown'a çevrilemeyen paragraf biçimi.")
            if block_warnings:
                blocks.append("<Markdown Exception>")
            if warnings is not None:
                warnings.extend("{}: {}".format(block_number, message) for message in block_warnings)
            if not in_code:
                blocks.append("```")
                in_code = True
            blocks.append(paragraph.getString())
            continue
        if in_code:
            blocks.append("```")
            in_code = False
        match = re.fullmatch(r"Heading ([1-6])", style)
        if match:
            text = "{} {}".format("#" * int(match.group(1)), text)
        elif style == "Quotations":
            text = "> " + text
        else:
            if style not in {
                "Standard", "Text body", "Text Body", "Body Text",
                "Preformatted Text", "List",
            }:
                text = "<Markdown Exception> " + text
                block_warnings.append("Markdown'a çevrilemeyen paragraf stili: {}.".format(style))
            level = getattr(paragraph, "NumberingLevel", -1)
            if level >= 0 and getattr(paragraph, "NumberingStyleName", ""):
                indent = "  " * level
                marker = "1." if getattr(paragraph, "NumberingIsNumber", False) else "-"
                text = "{}{} {}".format(indent, marker, text)
        if _has_unsupported_paragraph_formatting(paragraph, paragraph_baseline):
            text = "<Markdown Exception> " + text
            block_warnings.append("Markdown'a çevrilemeyen paragraf biçimi.")
        if warnings is not None:
            warnings.extend("{}: {}".format(block_number, message) for message in block_warnings)
        blocks.append(text)
    if in_code:
        blocks.append("```")
    while blocks and not blocks[-1]:
        blocks.pop()
    return "\n\n".join(blocks)


def _capture_character_baseline(document):
    baseline = {}
    paragraphs = document.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        paragraph = paragraphs.nextElement()
        if not hasattr(paragraph, "createEnumeration"):
            continue
        portions = paragraph.createEnumeration()
        while portions.hasMoreElements():
            portion = portions.nextElement()
            get_info = getattr(portion, "getPropertySetInfo", None)
            if get_info is None:
                continue
            values = baseline.setdefault(
                _character_key(paragraph, portion), {}
            )
            for prop in get_info().getProperties():
                if prop.Name.startswith("Char"):
                    values[prop.Name] = getattr(portion, prop.Name)
    return baseline


def _capture_paragraph_baseline(document):
    baseline = {}
    paragraphs = document.getText().createEnumeration()
    direct_value = uno.Enum("com.sun.star.beans.PropertyState", "DIRECT_VALUE")
    while paragraphs.hasMoreElements():
        paragraph = paragraphs.nextElement()
        get_state = getattr(paragraph, "getPropertyState", None)
        get_info = getattr(paragraph, "getPropertySetInfo", None)
        if get_state is None or get_info is None:
            continue
        key = _paragraph_key(paragraph)
        values = baseline.setdefault(key, {})
        for prop in get_info().getProperties():
            if (prop.Name.startswith("Para")
                    and get_state(prop.Name) == direct_value):
                values[prop.Name] = getattr(paragraph, prop.Name)
    return baseline


def html_for_markdown(source):
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark", {"html": False})
    parser.disable("image")
    return (
        '<!doctype html><html><head><meta charset="utf-8"></head><body>'
        + parser.render(source)
        + "</body></html>"
    )


def property_value(name, value):
    prop = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    prop.Name = name
    prop.Value = value
    return prop


class DocumentModifyListener(unohelper.Base, XModifyListener):
    def __init__(self, session, direction):
        self._session = session
        self._direction = direction

    def modified(self, event):
        self._session._document_modified(self._direction)

    def disposing(self, event):
        pass


class LiveMarkdownSession(unohelper.Base, XEventListener, XCallback):
    def __init__(self, context, source, status=None, delay=0.3):
        self._context = context
        self._source = source
        self._status = status or (lambda message: None)
        self._delay = delay
        self._lock = threading.Lock()
        self._timer = None
        self._generation = 0
        self._closed = False
        self._syncing = False
        self._source_mode = False
        self._listener = DocumentModifyListener(self, "source")
        self._markdown_text = source.getText().getString()
        self._active_index = None
        self._paragraph_sources = []
        self._poll_timer = None
        self._async = context.ServiceManager.createInstanceWithContext(
            "com.sun.star.awt.AsyncCallback", context
        )
        if self._async is None:
            raise RuntimeError("LibreOffice asenkron arayüzü kullanılamıyor.")

    def start(self):
        html_for_markdown("")
        try:
            from markitdown import MarkItDown
            MarkItDown
        except ImportError as error:
            raise RuntimeError(
                "MarkItDown modülü bulunamadı. LibreOffice Python ortamına "
                "'pip install markitdown' komutuyla kurun."
            ) from error
        self._source.addEventListener(self)
        self._source.addModifyListener(self._listener)
        if looks_like_markdown(self._markdown_text):
            self._paragraph_sources = split_markdown_blocks(self._markdown_text)
            self._render()
        else:
            self._status("Canlı Markdown biçimlendirmesi etkin.")
        self._start_cursor_poll()

    def _document_modified(self, direction):
        with self._lock:
            if self._closed or self._syncing:
                return
            self._generation += 1
            generation = self._generation
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(
                self._delay, self._enqueue, (generation,)
            )
            self._timer.daemon = True
            self._timer.start()

    def _enqueue(self, generation):
        with self._lock:
            if self._closed or generation != self._generation:
                return
        try:
            self._async.addCallback(self, generation)
        except Exception:
            LOG.exception("Canlı Markdown biçimlendirmesi kuyruğa eklenemedi")

    def notify(self, generation):
        with self._lock:
            if generation == -1:
                if not self._closed:
                    self._sync_active_cursor()
                return
            if self._closed or generation != self._generation:
                return
        text = self._source.getText().getString()
        if self._source_mode:
            self._markdown_text = text
            self._status("Kaynak Markdown düzenleniyor.")
            return
        index = self._cursor_paragraph_index()
        paragraphs = list(self._paragraphs())
        if 0 <= index < len(paragraphs):
            paragraph_text = paragraphs[index].getString()
            if looks_like_markdown(paragraph_text):
                self._format_paragraph(index, paragraph_text)
                if 0 <= index < len(self._paragraph_sources):
                    self._paragraph_sources[index] = paragraph_text
            elif 0 <= index < len(self._paragraph_sources):
                self._paragraph_sources[index] = paragraph_text
        self._markdown_text = "\n\n".join(self._paragraph_sources)
        self._status("Canlı Markdown biçimlendirmesi etkin.")

    def _paragraphs(self):
        try:
            enum = self._source.getText().createEnumeration()
        except Exception:
            return ()
        paragraphs = []
        while enum.hasMoreElements():
            paragraphs.append(enum.nextElement())
        return paragraphs

    def _cursor_offset(self):
        try:
            controller = self._source.getCurrentController()
            view_cursor = controller.getViewCursor()
            text = self._source.getText()
            start = text.createTextCursor()
            start.gotoStart(False)
            start.gotoRange(view_cursor, True)
            return len(start.getString())
        except Exception:
            return 0

    def _cursor_paragraph_index(self):
        offset = self._cursor_offset()
        length = 0
        for index, paragraph in enumerate(self._paragraphs()):
            length += len(paragraph.getString()) + 1
            if offset < length:
                return index
        return max(0, len(self._paragraph_sources) - 1)

    def _start_cursor_poll(self):
        if self._poll_timer is not None:
            self._poll_timer.cancel()
        self._poll_timer = threading.Timer(0.25, self._poll_cursor)
        self._poll_timer.daemon = True
        self._poll_timer.start()

    def _poll_cursor(self):
        if self._closed:
            return
        try:
            self._async.addCallback(self, -1)
        except Exception:
            pass
        self._start_cursor_poll()

    def _sync_active_cursor(self):
        if self._source_mode or self._syncing:
            return
        index = self._cursor_paragraph_index()
        if index == self._active_index:
            return
        if self._active_index is not None:
            self._hide_source_paragraph(self._active_index)
        self._active_index = index
        self._reveal_source_paragraph(index)

    def _reveal_source_paragraph(self, index):
        paragraphs = self._paragraphs()
        if not 0 <= index < len(paragraphs):
            return
        if not 0 <= index < len(self._paragraph_sources):
            self._paragraph_sources.extend(
                [""] * (index - len(self._paragraph_sources) + 1)
            )
        source = self._paragraph_sources[index]
        if not source:
            source = paragraphs[index].getString()
            self._paragraph_sources[index] = source
        if paragraphs[index].getString() == source:
            return
        self._syncing = True
        try:
            paragraphs[index].setString(source)
        finally:
            self._syncing = False

    def _hide_source_paragraph(self, index):
        paragraphs = self._paragraphs()
        if not 0 <= index < len(paragraphs):
            return
        text = paragraphs[index].getString()
        if looks_like_markdown(text):
            self._format_paragraph(index, text)
        if 0 <= index < len(self._paragraph_sources):
            self._paragraph_sources[index] = text

    def _format_paragraph(self, index, text):
        html = html_for_markdown(text)
        path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".html", delete=False
            ) as output:
                path = output.name
                output.write(html)
            paragraphs = self._paragraphs()
            if not 0 <= index < len(paragraphs):
                return
            paragraph = paragraphs[index]
            cursor = self._source.getText().createTextCursorByRange(paragraph)
            cursor_offset = self._cursor_offset()
            self._syncing = True
            try:
                cursor.setString("")
                cursor.insertDocumentFromURL(
                    uno.systemPathToFileUrl(path),
                    (property_value("FilterName", "HTML (StarWriter)"),),
                )
                self._restore_cursor(cursor_offset)
            finally:
                self._syncing = False
        finally:
            if path is not None:
                os.unlink(path)

    def _render(self):
        text = self._source.getText().getString()
        html = html_for_markdown(text)
        path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".html", delete=False
            ) as output:
                path = output.name
                output.write(html)
            self._syncing = True
            try:
                writer_text = self._source.getText()
                cursor_offset = self._cursor_offset()
                writer_text.setString("")
                cursor = writer_text.createTextCursor()
                cursor.insertDocumentFromURL(
                    uno.systemPathToFileUrl(path),
                    (property_value("FilterName", "HTML (StarWriter)"),),
                )
                self._source.setModified(True)
                self._markdown_text = text
                self._paragraph_sources = split_markdown_blocks(text)
                self._restore_cursor(cursor_offset)
            finally:
                self._syncing = False
            self._status("Canlı Markdown biçimlendirmesi etkin.")
        finally:
            if path is not None:
                os.unlink(path)

    def _cursor_offset(self):
        try:
            controller = self._source.getCurrentController()
            view_cursor = controller.getViewCursor()
            text = self._source.getText()
            start = text.createTextCursor()
            start.gotoStart(False)
            start.gotoRange(view_cursor, True)
            return len(start.getString())
        except Exception:
            return 0

    def _restore_cursor(self, offset):
        try:
            controller = self._source.getCurrentController()
            text = self._source.getText()
            cursor = text.createTextCursor()
            cursor.gotoStart(False)
            cursor.goRight(max(0, offset), False)
            controller.select(cursor)
        except Exception:
            pass

    def enter_source_mode(self):
        if self._source_mode:
            return
        if not looks_like_markdown(self._markdown_text):
            self._markdown_text = markitdown_markdown(self._source)
        self._syncing = True
        try:
            self._source.getText().setString(self._markdown_text)
        finally:
            self._syncing = False
        self._source_mode = True
        self._status("Kaynak Markdown düzenleniyor.")

    def enter_wysiwyg_mode(self):
        if not self._source_mode:
            return
        self._source_mode = False
        self._markdown_text = self._source.getText().getString()
        self._paragraph_sources = split_markdown_blocks(self._markdown_text)
        self._render()

    def get_markdown(self):
        if looks_like_markdown(self._markdown_text):
            return self._markdown_text
        return markitdown_markdown(self._source)

    def disposing(self, event):
        self.stop()

    def notifyEvent(self, event):
        pass

    def stop(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._generation += 1
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            if self._poll_timer is not None:
                self._poll_timer.cancel()
                self._poll_timer = None
        try:
            self._source.removeModifyListener(self._listener)
        except DisposedException:
            pass
        try:
            self._source.removeEventListener(self)
        except DisposedException:
            pass
        self._status("Canlı Markdown biçimlendirmesi durduruldu.")


class PreviewSession(unohelper.Base, XEventListener, XCallback):
    def __init__(self, context, source, status, delay=0.3, log=None):
        self._source = source
        self._status = status
        self._log = log
        self._delay = delay
        self._lock = threading.Lock()
        self._timer = None
        self._generation = 0
        self._closed = False
        self._preview = None
        self._source_events = False
        self._source_modifications = False
        self._preview_events = False
        self._preview_modifications = False
        self._source_listener = DocumentModifyListener(self, "source")
        self._preview_listener = DocumentModifyListener(self, "preview")
        self._paragraph_baseline = {}
        self._character_baseline = {}
        self._syncing = False
        self._conflicted = False
        self._pending_directions = set()
        self._context = context
        self._async = context.ServiceManager.createInstanceWithContext(
            "com.sun.star.awt.AsyncCallback", context
        )
        if self._async is None:
            raise RuntimeError("LibreOffice asenkron arayüzü kullanılamıyor.")

    def start(self):
        # Fail before creating a document if the parser is unavailable.
        html_for_markdown("")
        desktop = self._context.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.Desktop", self._context
        )
        self._preview = desktop.loadComponentFromURL(
            "private:factory/swriter", "_blank", 0, ()
        )
        if self._preview is None:
            raise RuntimeError("Önizleme belgesi oluşturulamadı.")
        self._preview.addEventListener(self)
        self._preview_events = True
        self._source.addEventListener(self)
        self._source_events = True
        self._source.addModifyListener(self._source_listener)
        self._source_modifications = True
        self._preview.addModifyListener(self._preview_listener)
        self._preview_modifications = True
        self._render()

    def _document_modified(self, direction):
        with self._lock:
            if self._closed or self._syncing or self._conflicted:
                return
            self._pending_directions.add(direction)
            self._generation += 1
            generation = self._generation
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._delay, self._enqueue, (generation,))
            self._timer.daemon = True
            self._timer.start()

    def _enqueue(self, generation):
        with self._lock:
            if self._closed or generation != self._generation:
                return
        try:
            self._async.addCallback(self, generation)
        except Exception:
            LOG.exception("Markdown önizleme güncellemesi kuyruğa eklenemedi")

    def notify(self, generation):
        with self._lock:
            if self._closed or generation != self._generation:
                return
            directions = set(self._pending_directions)
            self._pending_directions.clear()
        if len(directions) != 1:
            self._conflicted = True
            self._status(
                "Çakışma: kaynak ve önizleme değişti. "
                "'Markdown → Önizleme' veya 'Önizleme → Markdown' seçin."
            )
            return
        try:
            if directions == {"source"}:
                if self._preview.isModified():
                    self._conflicted = True
                    self._status(
                        "Çakışma: önizlemede eşitlenmemiş değişiklik var. "
                        "Senkronizasyon yönünü seçin."
                    )
                else:
                    self._render()
            else:
                self._write_preview_to_source()
        except Exception as error:
            LOG.exception("Markdown önizlemesi güncellenemedi")
            message = "Önizleme güncellenemedi: {}".format(error)
            self._status(message)
            if self._log is not None:
                self._log(message)

    def _render(self):
        html = html_for_markdown(self._source.getText().getString())
        path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".html", delete=False
            ) as output:
                path = output.name
                output.write(html)
            self._syncing = True
            try:
                text = self._preview.getText()
                text.setString("")
                cursor = text.createTextCursor()
                cursor.insertDocumentFromURL(
                    uno.systemPathToFileUrl(path),
                    (property_value("FilterName", "HTML (StarWriter)"),),
                )
                self._paragraph_baseline = _capture_paragraph_baseline(self._preview)
                self._character_baseline = _capture_character_baseline(self._preview)
                self._preview.setModified(False)
            finally:
                self._syncing = False
            self._status("Canlı önizleme etkin.")
        finally:
            if path is not None:
                os.unlink(path)

    def _write_preview_to_source(self):
        warnings = []
        markdown = markdown_for_writer(
            self._preview, self._paragraph_baseline, self._character_baseline,
            warnings,
        )
        self._syncing = True
        try:
            self._source.getText().setString(markdown)
            self._source.setModified(True)
            self._preview.setModified(False)
        finally:
            self._syncing = False
        if self._log is not None:
            for warning in warnings:
                self._log("<Markdown Exception> {}".format(warning))
        self._status("Önizleme değişiklikleri Markdown kaynağına aktarıldı.")

    def resolve_from_source(self):
        self._conflicted = False
        with self._lock:
            self._pending_directions.clear()
            self._generation += 1
        self._render()

    def resolve_from_preview(self):
        self._conflicted = False
        with self._lock:
            self._pending_directions.clear()
            self._generation += 1
        self._write_preview_to_source()

    def disposing(self, event):
        if event.Source == self._source:
            self._source_modifications = False
            self._source_events = False
        if event.Source == self._preview:
            self._preview_events = False
        self.stop()

    def notifyEvent(self, event):
        pass

    def stop(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._generation += 1
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        if self._source_modifications:
            try:
                self._source.removeModifyListener(self._source_listener)
            except DisposedException:
                pass
        if self._source_events:
            try:
                self._source.removeEventListener(self)
            except DisposedException:
                pass
        if self._preview_events:
            try:
                self._preview.removeEventListener(self)
            except DisposedException:
                pass
        if self._preview_modifications:
            try:
                self._preview.removeModifyListener(self._preview_listener)
            except DisposedException:
                pass
        self._status("Canlı önizleme durduruldu.")
