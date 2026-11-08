from types import SimpleNamespace
import inspect
import time

from music_bot.services.resolver_service import AudioResolver, _AUDIO_EXECUTOR_MAX_WORKERS
from music_bot.services.player_service import ValidatedAudioSource


def test_resolver_executor_is_bounded_for_small_instances():
    assert _AUDIO_EXECUTOR_MAX_WORKERS == 4


def test_search_cache_evicts_oldest_entry():
    old_max = AudioResolver._MAX_SEARCH_CACHE_ENTRIES
    old_cache = AudioResolver._search_cache
    AudioResolver._MAX_SEARCH_CACHE_ENTRIES = 2
    AudioResolver._search_cache = {}
    try:
        AudioResolver._store_search_cache("first", [{"title": "one"}])
        AudioResolver._store_search_cache("second", [{"title": "two"}])
        AudioResolver._store_search_cache("third", [{"title": "three"}])
        assert list(AudioResolver._search_cache) == ["second", "third"]
    finally:
        AudioResolver._MAX_SEARCH_CACHE_ENTRIES = old_max
        AudioResolver._search_cache = old_cache


def test_track_cache_is_bounded_and_expires_stale_entries():
    old_max = AudioResolver._MAX_TRACK_CACHE_ENTRIES
    old_cache = AudioResolver._track_cache
    AudioResolver._MAX_TRACK_CACHE_ENTRIES = 2
    AudioResolver._track_cache = {}
    try:
        AudioResolver._store_track_cache("old", SimpleNamespace(title="old"), timestamp=1.0)
        AudioResolver._store_track_cache("newer", SimpleNamespace(title="newer"), timestamp=2.0)
        AudioResolver._store_track_cache("newest", SimpleNamespace(title="newest"), timestamp=3.0)
        assert list(AudioResolver._track_cache) == ["newer", "newest"]
    finally:
        AudioResolver._MAX_TRACK_CACHE_ENTRIES = old_max
        AudioResolver._track_cache = old_cache


def test_pcm_buffer_default_is_two_seconds():
    parameter = inspect.signature(ValidatedAudioSource.__init__).parameters["buffer_size"]
    assert parameter.default == 100
