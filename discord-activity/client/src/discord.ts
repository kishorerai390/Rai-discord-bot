/**
 * Discord Embedded App SDK Integration Module
 * 
 * Implements:
 * 1. SDK instantiation & handshake (`ready()`)
 * 2. Activity OAuth2 authorize & authenticate handshake
 * 3. Voice channel & Guild discovery (`channelId`, `guildId`)
 * 4. Graceful development fallback when testing in standard browsers
 */

import { DiscordSDK } from '@discord/embedded-app-sdk';
import { DiscordUser } from './types';

const CLIENT_ID = import.meta.env.VITE_DISCORD_CLIENT_ID || '1457380609641938981';

// Check if running inside Discord Activity iframe
const queryParams = new URLSearchParams(window.location.search);
const isInsideDiscord = Boolean(queryParams.get('frame_id') || window.parent !== window);

export const discordSdk = isInsideDiscord ? new DiscordSDK(CLIENT_ID) : null;

export interface ActivityContext {
  currentUser: DiscordUser;
  channelId: string;
  guildId: string;
  isMock: boolean;
}

export async function initDiscordSdk(): Promise<ActivityContext> {
  if (discordSdk) {
    try {
      console.log('[Discord Activity] Initializing Embedded App SDK...');
      await discordSdk.ready();

      // 1. Authorize: get ephemeral OAuth2 code from Discord client
      const { code } = await discordSdk.commands.authorize({
        client_id: CLIENT_ID,
        response_type: 'code',
        state: '',
        prompt: 'none',
        scope: ['identify', 'guilds', 'rpc.activities.write'],
      });

      // 2. Token Exchange: exchange code with Activity backend bridge
      const tokenRes = await fetch('/api/token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code }),
      });
      const { access_token } = await tokenRes.json();

      // 3. Authenticate with SDK using exchanged access token
      const auth = await discordSdk.commands.authenticate({ access_token });

      const channelId = discordSdk.channelId || '123456789012345678';
      const guildId = discordSdk.guildId || '123456789012345678';

      console.log('[Discord Activity] Authenticated successfully as:', auth.user.username);
      return {
        currentUser: auth.user as DiscordUser,
        channelId,
        guildId,
        isMock: false,
      };
    } catch (err) {
      console.warn('[Discord Activity] Handshake failed, falling back to standalone session:', err);
    }
  }

  // Standalone Dev Fallback (for testing in standard browser without Discord iframe)
  return {
    currentUser: {
      id: '872384645373788170',
      username: 'theee.ug',
      discriminator: '0',
      avatar: null,
      global_name: 'TheRealRai',
    },
    channelId: 'dev-voice-channel',
    guildId: '123456789012345678',
    isMock: true,
  };
}

