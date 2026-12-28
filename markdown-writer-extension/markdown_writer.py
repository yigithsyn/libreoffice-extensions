import os
import sys
import logging

import uno
import unohelper
from com.sun.star.awt import XActionListener, XWindowListener
from com.sun.star.container import NoSuchElementException
from com.sun.star.lang import IllegalArgumentException
from com.sun.star.ui import XSidebarPanel, XToolPanel, XUIElement, XUIElementFactory


extension_dir = os.path.dirname(__file__)
if extension_dir not in sys.path:
    sys.path.insert(0, extension_dir)
from markdown_preview import PreviewSession


LOG = logging.getLogger(__name__)
IMPLEMENTATION = "org.yigithsyn.writer.markdown.SidebarFactory"
PANEL_RESOURCE = "private:resource/toolpanel/MarkdownWriterFactory/MarkdownWriterPanel"


class SidebarPanel(unohelper.Base, XUIElement, XToolPanel, XSidebarPanel):
    def __init__(self, context, frame, parent, resource_url):
        self._frame = frame
        self._resource_url = resource_url
        self._context = context
        self._session = None
        manager = context.ServiceManager
        self._window = manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControlContainer", context
        )
        self._window.setModel(manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControlContainerModel", context
        ))
        self._window.createPeer(parent.getToolkit(), parent)
        self._label = self._control(
            "FixedText", "status",
            {"Label": "İki belge de düzenlenebilir; değişiklikler karşılıklı aktarılır.",
             "MultiLine": True},
        )
        self._start = self._control("Button", "start", {"Label": "Önizlemeyi başlat"})
        self._stop = self._control("Button", "stop", {"Label": "Durdur"})
        self._source_to_preview = self._control(
            "Button", "source_to_preview", {"Label": "Markdown → Önizleme"}
        )
        self._preview_to_source = self._control(
            "Button", "preview_to_source", {"Label": "Önizleme → Markdown"}
        )
        self._log = self._control(
            "Edit", "log",
            {"MultiLine": True, "ReadOnly": True, "VScroll": True,
             "HScroll": False, "HardLineBreaks": False, "Border": 1},
        )
        self._listeners = [
            ActionListener(self._start_preview),
            ActionListener(self._stop_preview),
            ActionListener(self._resolve_from_source),
            ActionListener(self._resolve_from_preview),
            ResizeListener(self, parent),
        ]
        self._start.addActionListener(self._listeners[0])
        self._stop.addActionListener(self._listeners[1])
        self._source_to_preview.addActionListener(self._listeners[2])
        self._preview_to_source.addActionListener(self._listeners[3])
        parent.addWindowListener(self._listeners[4])
        self._listeners[4].resize()

    def _control(self, kind, name, properties):
        manager = self._context.ServiceManager
        control = manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControl" + kind, self._context
        )
        model = manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControl" + kind + "Model", self._context
        )
        for key, value in properties.items():
            setattr(model, key, value)
        control.setModel(model)
        control.createPeer(self._window.getPeer().getToolkit(), self._window.getPeer())
        self._window.addControl(name, control)
        return control

    def _set_status(self, message):
        self._label.getModel().Label = message

    def _append_log(self, message):
        text = self._log.getText() + message + "\n"
        self._log.setText(text)
        position = len(text.encode("utf-16-le")) // 2
        selection = uno.createUnoStruct("com.sun.star.awt.Selection")
        selection.Min = selection.Max = position
        self._log.setSelection(selection)

    def _start_preview(self, event):
        self._stop_preview(event)
        session = None
        try:
            session = PreviewSession(
                self._context, self._frame.getController().getModel(), self._set_status,
                log=self._append_log,
            )
            session.start()
        except Exception as error:
            LOG.exception("Markdown önizlemesi başlatılamadı")
            if session is not None:
                session.stop()
            message = "Önizleme başlatılamadı: {}".format(error)
            self._set_status(message)
            self._append_log(message)
            return
        self._session = session

    def _stop_preview(self, event):
        if self._session is not None:
            self._session.stop()
            self._session = None

    def _resolve_from_source(self, event):
        self._resolve("resolve_from_source")

    def _resolve_from_preview(self, event):
        self._resolve("resolve_from_preview")

    def _resolve(self, method_name):
        if self._session is None:
            self._set_status("Önce canlı önizlemeyi başlatın.")
            return
        try:
            getattr(self._session, method_name)()
        except Exception as error:
            LOG.exception("Markdown senkronizasyon çakışması çözülemedi")
            message = "Senkronizasyon başarısız: {}".format(error)
            self._set_status(message)
            self._append_log(message)

    @property
    def Frame(self):
        return self._frame

    @property
    def ResourceURL(self):
        return self._resource_url

    @property
    def Type(self):
        return 7

    @property
    def Window(self):
        return self._window

    def getRealInterface(self):
        return self

    def createAccessible(self, parent):
        return self._window

    def getHeightForWidth(self, width):
        size = uno.createUnoStruct("com.sun.star.ui.LayoutSize")
        size.Minimum = 260
        size.Preferred = 320
        size.Maximum = -1
        return size

    def getMinimalWidth(self):
        return 220


class ActionListener(unohelper.Base, XActionListener):
    def __init__(self, callback):
        self._callback = callback

    def actionPerformed(self, event):
        self._callback(event)

    def disposing(self, event):
        pass


class ResizeListener(unohelper.Base, XWindowListener):
    def __init__(self, panel, parent):
        self._panel = panel
        self._parent = parent

    def resize(self):
        bounds = self._parent.getPosSize()
        width = max(40, bounds.Width - 16)
        self._panel._window.setPosSize(0, 0, bounds.Width, bounds.Height, 15)
        self._panel._label.setPosSize(8, 8, width, 60, 15)
        self._panel._start.setPosSize(8, 72, width, 26, 15)
        self._panel._stop.setPosSize(8, 102, width, 26, 15)
        self._panel._source_to_preview.setPosSize(8, 132, width, 26, 15)
        self._panel._preview_to_source.setPosSize(8, 162, width, 26, 15)
        self._panel._log.setPosSize(8, 196, width, max(48, bounds.Height - 204), 15)

    def windowResized(self, event):
        self.resize()

    def windowShown(self, event):
        self.resize()

    def windowMoved(self, event):
        pass

    def windowHidden(self, event):
        pass

    def disposing(self, event):
        self._panel._stop_preview(event)


class SidebarFactory(unohelper.Base, XUIElementFactory):
    def __init__(self, context):
        self._context = context

    def createUIElement(self, resource_url, arguments):
        if resource_url != PANEL_RESOURCE:
            raise NoSuchElementException(resource_url, self)
        properties = {argument.Name: argument.Value for argument in arguments}
        parent = properties.get("ParentWindow")
        if parent is None:
            raise IllegalArgumentException("ParentWindow is required.", self, 1)
        return SidebarPanel(
            self._context, properties.get("Frame"), parent, resource_url
        )


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    SidebarFactory, IMPLEMENTATION, (IMPLEMENTATION,)
)
