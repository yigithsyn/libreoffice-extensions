"""Verify an installed MarkdownWriter OXT against an isolated LibreOffice."""
import os
import time
import uuid

import uno


local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext(
    "com.sun.star.bridge.UnoUrlResolver", local
)
context = resolver.resolve(os.environ["MARKDOWN_TEST_UNO_URL"])
manager = context.ServiceManager
desktop = manager.createInstanceWithContext("com.sun.star.frame.Desktop", context)
factory = manager.createInstanceWithContext(
    "org.yigithsyn.writer.markdown.SidebarFactory", context
)
assert factory is not None
source = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
preview = None


def prop(name, value):
    result = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    result.Name = name
    result.Value = value
    return result


def wait_for(predicate, diagnostic=None):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(0.05)
    detail = diagnostic() if diagnostic is not None else ""
    raise AssertionError(
        "Timed out waiting for the installed extension. {}".format(detail)
    )


def find_preview(expected):
    documents = desktop.getComponents().createEnumeration()
    while documents.hasMoreElements():
        document = documents.nextElement()
        if (document != source and document.supportsService("com.sun.star.text.TextDocument")
                and expected in document.getText().getString()):
            return document


try:
    token = "MarkdownTest" + uuid.uuid4().hex
    source.getText().setString("# " + token)
    frame = source.getCurrentController().getFrame()
    panel = factory.createUIElement(
        "private:resource/toolpanel/MarkdownWriterFactory/MarkdownWriterPanel",
        (prop("Frame", frame), prop("ParentWindow", frame.getContainerWindow())),
    )
    button = panel.Window.getControl("start")
    assert button.getAccessibleContext().doAccessibleAction(0)
    preview = wait_for(lambda: find_preview(token))
    assert preview.getText().createEnumeration().nextElement().ParaStyleName == "Heading 1"
    status = panel.Window.getControl("status")
    source.getText().setString("# " + token + " updated")
    wait_for(
        lambda: token + " updated" in preview.getText().getString(),
        lambda: "source={!r}, preview={!r}, status={!r}".format(
            source.getText().getString(), preview.getText().getString(),
            status.getModel().Label,
        ),
    )
    source.getText().setString("Plain source")
    wait_for(lambda: "Plain source" in preview.getText().getString())
    preview.getText().setString("User edit " + token)
    wait_for(lambda: source.getText().getString() == "User edit " + token)
    text = preview.getText()
    cursor = text.createTextCursor()
    cursor.gotoStart(False)
    cursor.gotoEnd(True)
    cursor.CharUnderline = 1
    wait_for(lambda: "<Markdown Exception>" in source.getText().getString())
    log = panel.Window.getControl("log")
    wait_for(lambda: "<Markdown Exception>" in log.getText())
    assert "1: Markdown'a çevrilemeyen" in log.getText()
    assert token not in log.getText()
    source.getText().setString("Plain source reset")
    wait_for(lambda: "Plain source reset" in preview.getText().getString())
    preview.getText().setString("Preview conflict " + token)
    source.getText().setString("Source conflict " + token)
    wait_for(lambda: "Çakışma" in status.getModel().Label)
    panel.Window.getControl("preview_to_source").getAccessibleContext().doAccessibleAction(0)
    wait_for(lambda: source.getText().getString() == "Preview conflict " + token)
finally:
    if preview is not None:
        preview.dispose()
    source.dispose()
