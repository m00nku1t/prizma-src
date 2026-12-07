"""Источник перетаскивания для macOS (чистый Python: PyObjC-классы не компилируются Cython)."""
import objc
from Foundation import NSObject


class PrizmaDragSource(NSObject, protocols=[objc.protocolNamed("NSDraggingSource")]):
    def draggingSession_sourceOperationMaskForDraggingContext_(self, session, context):
        return 1  # NSDragOperationCopy
