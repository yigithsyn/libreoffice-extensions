import os
import sys

import unohelper
from com.sun.star.task import XJob, XJobExecutor

extension_dir = os.path.dirname(__file__)
if extension_dir not in sys.path:
    sys.path.insert(0, extension_dir)
from markdown_preview import LiveMarkdownSession


JOB = "org.yigithsyn.writer.markdown.LiveMarkdownJob"
ADDON = "org.yigithsyn.writer.markdown.LiveMarkdown"
SESSIONS = []


def watch_document(context, document):
    if document is None or not document.supportsService(
        "com.sun.star.text.TextDocument"
    ):
        return None
    for session in SESSIONS:
        if getattr(session, "_source", None) is document:
            return session
    session = LiveMarkdownSession(context, document)
    session.start()
    SESSIONS.append(session)
    return session


class LiveMarkdownJob(unohelper.Base, XJob):
    def __init__(self, context):
        self.context = context

    def execute(self, args):
        environment = next(
            (arg.Value for arg in args if arg.Name == "Environment"), ()
        )
        document = next(
            (arg.Value for arg in environment if arg.Name == "Model"), None
        )
        if document is not None:
            watch_document(self.context, document)
        return None


class LiveMarkdown(unohelper.Base, XJobExecutor):
    def __init__(self, context):
        self.context = context

    def trigger(self, args):
        manager = self.context.ServiceManager
        desktop = manager.createInstanceWithContext(
            "com.sun.star.frame.Desktop", self.context
        )
        document = desktop.getCurrentComponent()
        if args == "start":
            watch_document(self.context, document)
        elif args == "stop":
            for session in list(SESSIONS):
                if getattr(session, "_source", None) is document:
                    session.stop()
                    SESSIONS.remove(session)
        elif args == "source":
            session = watch_document(self.context, document)
            if session is not None:
                session.enter_source_mode()
        elif args == "wysiwyg":
            session = watch_document(self.context, document)
            if session is not None:
                session.enter_wysiwyg_mode()


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    LiveMarkdownJob, JOB, (JOB,)
)
g_ImplementationHelper.addImplementation(
    LiveMarkdown, ADDON, (ADDON,)
)
