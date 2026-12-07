import unittest
from unittest.mock import MagicMock, AsyncMock, patch
from music_bot.services.spotify_service import SpotifyService, SpotifyItemType
import voicelink

class TestSpotifyAndNodeResilience(unittest.IsolatedAsyncioTestCase):
    def test_spotify_url_cleaning_with_quotes_and_si(self):
        dirty_url = "'https://open.spotify.com/playlist/04wyLWYsskgWjn9827AQj3?si=_MFaHHfbTIO3vVPGV-Kg_A'"
        result = SpotifyService.match_spotify_link(dirty_url)
        self.assertIsNotNone(result)
        item_type, item_id = result
        self.assertEqual(item_type, SpotifyItemType.PLAYLIST)
        self.assertEqual(item_id, "04wyLWYsskgWjn9827AQj3")

    def test_spotify_url_cleaning_with_double_quotes(self):
        dirty_url = '"https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT?si=abc123xyz"'
        result = SpotifyService.match_spotify_link(dirty_url)
        self.assertIsNotNone(result)
        item_type, item_id = result
        self.assertEqual(item_type, SpotifyItemType.TRACK)
        self.assertEqual(item_id, "4cOdK2wGLETKBW3PvgPWqT")

    async def test_controller_node_auto_failover_when_node_unavailable(self):
        from voicelink.views.controller import InteractiveController
        mock_player = MagicMock()
        mock_player.node = MagicMock()
        mock_player.node._available = False

        mock_alt_node = MagicMock()
        mock_alt_node._available = True

        controller = InteractiveController(player=mock_player)
        mock_interaction = MagicMock()
        mock_interaction.user.voice.channel = mock_player.channel

        with patch("voicelink.NodePool.get_node", return_value=mock_alt_node):
            with patch("voicelink.views.controller.send_localized_message", new_callable=AsyncMock) as mock_msg:
                can_proceed = await controller.interaction_check(mock_interaction)
                self.assertEqual(controller.player.node, mock_alt_node)
                self.assertTrue(can_proceed)
                mock_msg.assert_not_called()

if __name__ == "__main__":
    unittest.main()

