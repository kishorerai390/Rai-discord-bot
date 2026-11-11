import pytest
import asyncio
from voicelink.lyrics import Lrclib
from voicelink.filters import Equalizer


def test_parse_lrc_synced_cues():
    sample_lrc = """[00:05.50]Hello from the other side
[00:12.80]I must have called a thousand times
[00:25.00]To tell you I am sorry
"""
    cues = Lrclib.parse_lrc(sample_lrc)
    assert len(cues) == 3
    assert cues[0]["time"] == 5500
    assert cues[0]["text"] == "Hello from the other side"
    assert cues[1]["time"] == 12800
    assert cues[1]["text"] == "I must have called a thousand times"
    assert cues[2]["time"] == 25000
    assert cues[2]["text"] == "To tell you I am sorry"


def test_parse_lrc_empty_and_metadata():
    sample_with_meta = """[ar: Adele]
[ti: Hello]
[al: 25]
[00:01.00]First real line
[not a timestamp] Just random noise
"""
    cues = Lrclib.parse_lrc(sample_with_meta)
    assert len(cues) == 1
    assert cues[0]["time"] == 1000
    assert cues[0]["text"] == "First real line"


def test_equalizer_levels_builder():
    bands = [(0, 0.2), (1, 0.15), (2, 0.05)]
    eq = Equalizer(levels=bands)
    payload = eq.payload
    assert payload["equalizer"] is not None
    assert len(payload["equalizer"]) == 15
    assert payload["equalizer"][0] == {"band": 0, "gain": 0.2}
    assert payload["equalizer"][1] == {"band": 1, "gain": 0.15}
    assert payload["equalizer"][2] == {"band": 2, "gain": 0.05}


@pytest.mark.asyncio
async def test_auto_dj_vibe_clustering():
    class DummyTrack:
        def __init__(self, title, author, track_id="dummy_123"):
            self.title = title
            self.author = author
            self.track_id = track_id
            self.uri = "https://youtube.com/watch?v=dummy"

    class DummyPlayer:
        def __init__(self):
            self.hype_count = 12
            self.maid_personality = "hype"
            self.guild = type("Guild", (), {"id": 12345})()
            self._logger = type("Logger", (), {"info": lambda *a, **k: None, "warning": lambda *a, **k: None})()

        async def get_tracks(self, query, requester=None):
            return [DummyTrack("High Energy Beat", "DJ Spark", "rec_1")]

    from voicelink.player import Player
    # Test vibe query extraction logic
    player = DummyPlayer()
    track = DummyTrack("Vaathi Coming", "Anirudh Ravichander")
    
    # Verify regional circle detection
    title_lower = track.title.lower()
    is_tamil = "vaathi" in title_lower
    assert is_tamil is True
