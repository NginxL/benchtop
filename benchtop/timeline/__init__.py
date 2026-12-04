"""Timeline model and interchange formats (FCPXML, OTIO, EDL)."""
from __future__ import annotations

import os

from .model import Clip, Marker, Segment, Timeline


def read_timeline_file(path: str) -> Timeline:
    """Read a timeline exported from Resolve (File > Export > Timeline)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".fcpxml", ".xml"):
        from .fcpxml import read_fcpxml
        return read_fcpxml(path)
    if ext == ".fcpxmld":
        from .fcpxml import read_fcpxml
        return read_fcpxml(os.path.join(path, "Info.fcpxml"))
    if ext == ".otio":
        from .otio import read_otio
        return read_otio(path)
    raise ValueError("Use an .fcpxml or .otio timeline. In Resolve: File > Export > Timeline.")


__all__ = ["Clip", "Marker", "Segment", "Timeline", "read_timeline_file"]
