import json

from benchtop.timeline import Marker, Segment, read_timeline_file
from benchtop.timeline.fcpxml import path_to_url, read_fcpxml, rewrite_paths, url_to_path, write_fcpxml
from benchtop.timeline.otio import read_otio
from benchtop.timeline.otio import rewrite_paths as otio_rewrite


def test_urls():
    assert url_to_path("file:///Volumes/A%20Drive/clip.mov") == "/Volumes/A Drive/clip.mov"
    assert url_to_path("file:///C:/Media/clip.mov") == "C:/Media/clip.mov"
    assert url_to_path(path_to_url("/Users/me/My Clip.mov")) == "/Users/me/My Clip.mov"


def test_fcpxml_round_trip(tmp_path):
    out = str(tmp_path / "cut.fcpxml")
    segs = [Segment("/media/a.mov", 24, 96, source_tc_start=86400), Segment("/media/a.mov", 120, 144, source_tc_start=86400),
            Segment("/media/b.mov", 0, 48)]
    write_fcpxml(out, "Test - Cut", segs, 24, 1920, 1080, start_frame=86400, markers=[Marker(80, "SH010", "sky")])
    tl = read_fcpxml(out)
    assert tl.name == "Test - Cut"
    assert tl.start_frame == 86400
    v = tl.video(1)
    assert [(c.path, c.src_in, c.src_out, c.rec_in) for c in v] == [
        ("/media/a.mov", 24, 96, 0), ("/media/a.mov", 120, 144, 72), ("/media/b.mov", 0, 48, 96)]
    assert v[0].source_tc_start == 86400
    assert [(m.frame, m.name) for m in tl.markers] == [(80, "SH010")]


def test_fcpxml_ntsc(tmp_path):
    out = str(tmp_path / "ntsc.fcpxml")
    write_fcpxml(out, "NTSC", [Segment("/m/c.mov", 0, 1001)], "23.976")
    tl = read_fcpxml(out)
    assert tl.video(1)[0].src_out == 1001
    assert 'frameDuration="1001/24000s"' in open(out).read()


def test_fcpxml_connected_clip(tmp_path):
    xml = """<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE fcpxml><fcpxml version="1.10"><resources>
      <format id="r1" frameDuration="1/24s" width="1920" height="1080"/>
      <asset id="r2" name="a.mov" start="3600s" duration="100s" hasVideo="1" hasAudio="1" format="r1"><media-rep kind="original-media" src="file:///m/a.mov"/></asset>
      <asset id="r3" name="b.mov" start="0s" duration="100s" hasVideo="1" hasAudio="0" format="r1"><media-rep kind="original-media" src="file:///m/b.mov"/></asset>
    </resources><library><event name="e"><project name="Edit"><sequence format="r1" tcStart="3600s" duration="20s"><spine>
      <asset-clip ref="r2" offset="3600s" start="3610s" duration="10s" name="a">
        <asset-clip ref="r3" lane="1" offset="3612s" start="5s" duration="2s" name="b"/>
        <marker start="3611s" duration="1/24s" value="M1"/>
      </asset-clip>
    </spine></sequence></project></event></library></fcpxml>"""
    p = tmp_path / "in.fcpxml"
    p.write_text(xml)
    tl = read_timeline_file(str(p))
    a = tl.video(1)[0]
    b = tl.video(2)[0]
    assert (a.src_in, a.rec_in, a.duration) == (240, 0, 240)
    assert (b.src_in, b.rec_in, b.duration) == (120, 48, 48)
    assert tl.markers[0].frame == 24
    assert len(tl.audio()) == 1  # b has no audio; a's audio on A1


def test_fcpxml_rewrite(tmp_path):
    out = str(tmp_path / "a.fcpxml")
    write_fcpxml(out, "T", [Segment("/old/a.mov", 0, 24)], 24)
    fixed = str(tmp_path / "b.fcpxml")
    assert rewrite_paths(out, fixed, {"/old/a.mov": "/new/A Drive/a.mov"}) == 1
    assert read_fcpxml(fixed).video(1)[0].path == "/new/A Drive/a.mov"


def _otio(path):
    data = {
        "OTIO_SCHEMA": "Timeline.1", "name": "Cut 3",
        "global_start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 86400.0},
        "tracks": {"OTIO_SCHEMA": "Stack.1", "markers": [], "children": [
            {"OTIO_SCHEMA": "Track.1", "kind": "Video", "children": [
                {"OTIO_SCHEMA": "Gap.1", "source_range": {"OTIO_SCHEMA": "TimeRange.1",
                    "duration": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 24.0},
                    "start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 0.0}}},
                {"OTIO_SCHEMA": "Clip.2", "name": "a.mov",
                 "source_range": {"OTIO_SCHEMA": "TimeRange.1",
                    "duration": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 48.0},
                    "start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 86424.0}},
                 "media_references": {"DEFAULT_MEDIA": {"OTIO_SCHEMA": "ExternalReference.1", "target_url": "file:///m/a.mov",
                    "available_range": {"OTIO_SCHEMA": "TimeRange.1",
                        "duration": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 2400.0},
                        "start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 86400.0}}}},
                 "active_media_reference_key": "DEFAULT_MEDIA",
                 "markers": [{"OTIO_SCHEMA": "Marker.2", "name": "VFX", "color": "RED",
                    "marked_range": {"OTIO_SCHEMA": "TimeRange.1",
                        "duration": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 12.0},
                        "start_time": {"OTIO_SCHEMA": "RationalTime.1", "rate": 24.0, "value": 86430.0}},
                    "metadata": {"Resolve_OTIO": {"Note": "sky"}}}]},
            ]},
        ]},
    }
    with open(path, "w") as f:
        json.dump(data, f)


def test_otio_read_and_rewrite(tmp_path):
    p = str(tmp_path / "t.otio")
    _otio(p)
    tl = read_otio(p)
    c = tl.video(1)[0]
    assert (c.path, c.src_in, c.src_out, c.rec_in, c.source_tc_start) == ("/m/a.mov", 24, 72, 24, 86400)
    m = tl.markers[0]
    assert (m.frame, m.color, m.note, m.duration) == (30, "Red", "sky", 12)
    out = str(tmp_path / "fixed.otio")
    assert otio_rewrite(p, out, {"/m/a.mov": "/x/a.mov"}) == 1
    assert read_otio(out).video(1)[0].path == "/x/a.mov"
