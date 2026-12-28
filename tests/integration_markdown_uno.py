"""Run with LibreOffice Python against an isolated listening LibreOffice."""
import os
from pathlib import Path
import sys
import time

import uno

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "markdown-writer-extension"))
from markdown_preview import PreviewSession
from markdown_writer import SidebarPanel


local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext(
    "com.sun.star.bridge.UnoUrlResolver", local
)
context = resolver.resolve(os.environ["MARKDOWN_TEST_UNO_URL"])
desktop = context.ServiceManager.createInstanceWithContext(
    "com.sun.star.frame.Desktop", context
)
source = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
messages = []
session = PreviewSession(context, source, messages.append, delay=0.1)


def wait_for(predicate):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("Timed out. Status: {}".format(messages))


try:
    source.getText().setString("# Başlık\n\n**Kalın** ve *italik*\n\n- Bir\n- İki")
    session.start()
    preview = session._preview
    assert "Başlık" in preview.getText().getString()
    assert "**Kalın**" not in preview.getText().getString()
    assert source.getText().getString().startswith("# Başlık")
    paragraphs = preview.getText().createEnumeration()
    heading = paragraphs.nextElement()
    assert heading.ParaStyleName == "Heading 1", heading.ParaStyleName
    paragraph = paragraphs.nextElement()
    portions = paragraph.createEnumeration()
    styles = {}
    while portions.hasMoreElements():
        portion = portions.nextElement()
        styles[portion.getString()] = (portion.CharWeight, portion.CharPosture)
    assert any("Kalın" in key and weight >= 150 for key, (weight, _) in styles.items()), styles
    assert any("italik" in key and posture != uno.Enum(
        "com.sun.star.awt.FontSlant", "NONE"
    ) for key, (_, posture) in styles.items()), styles
    first_item = paragraphs.nextElement()
    assert first_item.NumberingLevel >= 0

    source.getText().setString("# Yeni başlık\n\nSonuç")
    wait_for(lambda: "Yeni başlık" in preview.getText().getString())

    source.getText().setString("Düz metin")
    wait_for(lambda: "Düz metin" in preview.getText().getString())
    preview_text = preview.getText()
    preview_text.setString("İki yönlü düzenleme")
    cursor = preview_text.createTextCursor()
    cursor.gotoStart(False)
    cursor.gotoEnd(True)
    cursor.CharWeight = 150.0
    wait_for(lambda: "İki yönlü düzenleme" in source.getText().getString())
    assert source.getText().getString() == "**İki yönlü düzenleme**", repr(
        source.getText().getString()
    )
    assert preview.getText().getString() == "İki yönlü düzenleme"
    cursor.CharUnderline = 1
    wait_for(lambda: "<Markdown Exception>" in source.getText().getString())

    source.getText().setString("# Kaynak çakışması")
    preview.getText().setString("Önizleme seçimi")
    wait_for(lambda: any("Çakışma" in item for item in messages))
    assert source.getText().getString() == "# Kaynak çakışması"
    session.resolve_from_preview()
    assert "Önizleme seçimi" in source.getText().getString()

    messages.clear()
    source.getText().setString("Kaynak kazanır")
    preview.getText().setString("Önizleme kaybeder")
    wait_for(lambda: any("Çakışma" in item for item in messages))
    session.resolve_from_source()
    assert "Kaynak kazanır" in preview.getText().getString()
finally:
    session.stop()
    if session._preview is not None:
        session._preview.dispose()
    source.dispose()

source = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
panel = SidebarPanel(
    context, source.getCurrentController().getFrame(),
    source.getCurrentController().getFrame().getContainerWindow(), "test"
)
try:
    panel._start_preview(None)
    assert panel._session is not None, panel._label.getModel().Label
    log = panel._window.getControl("log")
    assert log.getModel().ReadOnly
    assert log.getText() == ""
    preview = panel._session._preview
    preview.getText().setString("Günlük sınaması")
    wait_for(lambda: "Günlük sınaması" in source.getText().getString())
    assert log.getText() == ""
    cursor = preview.getText().createTextCursor()
    cursor.gotoStart(False)
    cursor.gotoEnd(True)
    cursor.CharUnderline = 1
    wait_for(lambda: "<Markdown Exception>" in log.getText())
    assert "1: Markdown'a çevrilemeyen" in log.getText()
    assert "Günlük sınaması" not in log.getText()
    assert "<Markdown Exception>" in source.getText().getString()
    panel._session._preview.dispose()
    assert panel._session._closed
finally:
    panel._stop_preview(None)
    source.dispose()

source = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
session = PreviewSession(context, source, messages.append, delay=0.1)
session.start()
preview = session._preview
source.dispose()
assert session._closed
preview.dispose()
