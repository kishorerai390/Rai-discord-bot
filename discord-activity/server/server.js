/**
 * Rem Discord Music Activity — Backend Bridge Server
 * 
 * Handles:
 * 1. Discord Embedded App SDK OAuth2 token exchange (/api/token)
 * 2. Secure proxy integration to Rem MusicMaid core on Render
 * 3. Real-time multi-participant WebSocket state synchronization
 * 4. Categorized Tamil & Indian Pop music discovery catalog
 * 5. Vote-to-skip consensus management
 */

require('dotenv').config();
const http = require('http');
const express = require('express');
const cors = require('cors');
const { WebSocketServer, WebSocket } = require('ws');

const app = express();
const server = http.createServer(app);

const PORT = process.env.PORT || 3001;
const MUSICMAID_API_URL = (process.env.MUSICMAID_API_URL || 'https://rai-discord-bot.onrender.com').replace(/\/$/, '');
const DISCORD_CLIENT_ID = process.env.DISCORD_CLIENT_ID || '1457380609641938981';
const DISCORD_CLIENT_SECRET = process.env.DISCORD_CLIENT_SECRET || '';

app.use(cors());
app.use(express.json());

// In-memory channel rooms for multi-participant WebSocket synchronization
// Map<channelId, { participants: Map<userId, user>, skipVotes: Set<userId>, currentTrack: any }>
const channelRooms = new Map();

function getOrCreateRoom(channelId) {
  if (!channelRooms.has(channelId)) {
    channelRooms.set(channelId, {
      participants: new Map(),
      skipVotes: new Set(),
      lastState: null,
    });
  }
  return channelRooms.get(channelId);
}

// =========================================================================
// 1. DISCORD EMBEDDED APP SDK OAUTH2 TOKEN EXCHANGE
// =========================================================================
app.post('/api/token', async (req, res) => {
  const { code } = req.body;
  if (!code) {
    return res.status(400).json({ error: 'Authorization code is required' });
  }

  try {
    const params = new URLSearchParams({
      client_id: DISCORD_CLIENT_ID,
      client_secret: DISCORD_CLIENT_SECRET,
      grant_type: 'authorization_code',
      code: code,
    });

    const response = await fetch('https://discord.com/api/oauth2/token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: params.toString(),
    });

    const data = await response.json();
    if (!response.ok) {
      console.warn('[Discord Activity Auth] Discord token exchange failed:', data);
      return res.status(response.status).json(data);
    }

    return res.json({ access_token: data.access_token });
  } catch (err) {
    console.error('[Discord Activity Auth] Error exchanging token:', err);
    return res.status(500).json({ error: 'Failed to exchange authorization code' });
  }
});

// =========================================================================
// 2. DISCOVERY CATALOG (Tamil, South Indian, Film & Pop)
// =========================================================================
const GENRE_CATALOG = [
  {
    id: 'tamil_pop',
    title: 'Tamil Pop',
    subtitle: 'High-energy chartbusters & modern Tamil indie',
    gradient: 'from-amber-500 to-rose-600',
    cover: '/covers/tamil_pop.jpg',
    tracks: [
      { title: 'Naa Ready', artist: 'Anirudh Ravichander, Thalapathy Vijay', query: 'Naa Ready Leo' },
      { title: 'Hukum - Thalaivar Alappara', artist: 'Anirudh Ravichander', query: 'Hukum Jailer' },
      { title: 'Badass', artist: 'Anirudh Ravichander', query: 'Badass Leo Anirudh' },
      { title: 'Arabic Kuthu', artist: 'Anirudh Ravichander, Jonita Gandhi', query: 'Arabic Kuthu Beast' },
      { title: 'Enjoy Enjaami', artist: 'Dhee, Arivu, Santhosh Narayanan', query: 'Enjoy Enjaami' },
    ]
  },
  {
    id: 'tamil_film',
    title: 'Tamil Film Music',
    subtitle: 'Timeless cinematic melodies & blockbuster OSTs',
    gradient: 'from-purple-600 to-indigo-800',
    cover: '/covers/tamil_film.jpg',
    tracks: [
      { title: 'Kadhale Kadhale', artist: 'Govind Vasantha, Chinmayi', query: 'Kadhale Kadhale 96' },
      { title: 'Vaseegara', artist: 'Harris Jayaraj, Bombay Jayashri', query: 'Vaseegara Minnale' },
      { title: 'Nenjame Nenjame', artist: 'A.R. Rahman, Shakthisree Gopalan', query: 'Nenjame Nenjame Maamannan' },
      { title: 'Munbe Vaa', artist: 'A.R. Rahman, Naresh Iyer, Shreya Ghoshal', query: 'Munbe Vaa Sillunu Oru Kaadhal' },
      { title: 'Hosanna', artist: 'A.R. Rahman, Vijay Prakash, Suzanne D\'Mello', query: 'Hosanna Vinnaithaandi Varuvaayaa' },
    ]
  },
  {
    id: 'south_indian_film',
    title: 'South Indian Film Music',
    subtitle: 'Epic anthems from Telugu, Malayalam, Kannada & Tamil cinema',
    gradient: 'from-rose-500 to-pink-600',
    cover: '/covers/south_indian.jpg',
    tracks: [
      { title: 'Oo Antava Mava', artist: 'Devi Sri Prasad, Indravathi Chauhan', query: 'Oo Antava Mava Pushpa' },
      { title: 'Naatu Naatu', artist: 'M.M. Keeravaani, Rahul Sipligunj, Kaala Bhairava', query: 'Naatu Naatu RRR' },
      { title: 'Samajavaragamana', artist: 'Thaman S, Sid Sriram', query: 'Samajavaragamana Ala Vaikunthapurramuloo' },
      { title: 'Illuminati', artist: 'Sushin Shyam, Dabzee', query: 'Illuminati Aavesham' },
      { title: 'Manasilaayo', artist: 'Anirudh Ravichander, Malaysia Vasudevan', query: 'Manasilaayo Vettaiyan' },
    ]
  },
  {
    id: 'indian_film_music',
    title: 'Indian Film Music',
    subtitle: 'Nationwide Bollywood & Pan-Indian anthems',
    gradient: 'from-orange-500 to-amber-600',
    cover: '/covers/indian_film.jpg',
    tracks: [
      { title: 'Chaleya', artist: 'Arijit Singh, Shilpa Rao, Anirudh', query: 'Chaleya Jawan' },
      { title: 'Kesariya', artist: 'Arijit Singh, Pritam', query: 'Kesariya Brahmastra' },
      { title: 'Tauba Tauba', artist: 'Karan Aujla', query: 'Tauba Tauba Bad Newz' },
      { title: 'Tum Hi Ho', artist: 'Arijit Singh, Mithoon', query: 'Tum Hi Ho Aashiqui 2' },
      { title: 'Jai Ho', artist: 'A.R. Rahman, Sukhwinder Singh', query: 'Jai Ho Slumdog Millionaire' },
    ]
  },
  {
    id: 'indian_pop',
    title: 'Indian Pop',
    subtitle: 'Trending independent non-film pop & fusion',
    gradient: 'from-cyan-600 to-blue-700',
    cover: '/covers/indian_pop.jpg',
    tracks: [
      { title: 'Gimme Gimme', artist: 'Armaan Malik', query: 'Gimme Gimme Armaan Malik' },
      { title: 'Husn', artist: 'Anuv Jain', query: 'Husn Anuv Jain' },
      { title: 'Tu Hai Kahan', artist: 'AUR', query: 'Tu Hai Kahan AUR' },
      { title: 'Baarishein', artist: 'Anuv Jain', query: 'Baarishein Anuv Jain' },
      { title: 'Pasoori', artist: 'Ali Sethi, Shae Gill', query: 'Pasoori Coke Studio' },
    ]
  },
  {
    id: 'kollywood_pop',
    title: 'Kollywood Pop',
    subtitle: 'Vibrant modern synthesizer rhythms & street anthems',
    gradient: 'from-emerald-600 to-teal-800',
    cover: '/covers/kollywood.jpg',
    tracks: [
      { title: 'Rowdy Baby', artist: 'Dhanush, Dhee, Yuvan Shankar Raja', query: 'Rowdy Baby Maari 2' },
      { title: 'Vaathi Coming', artist: 'Anirudh Ravichander, Gana Balachandar', query: 'Vaathi Coming Master' },
      { title: 'Jalabulanjangu', artist: 'Anirudh Ravichander', query: 'Jalabulanjangu Don' },
      { title: 'Kutty Story', artist: 'Thalapathy Vijay, Anirudh', query: 'Kutty Story Master' },
    ]
  }
];

app.get('/api/activity/genres', (req, res) => {
  res.json({ success: true, data: { genres: GENRE_CATALOG } });
});

// =========================================================================
// 3. MUSICMAID CORE PROXY INTEGRATION
// =========================================================================
app.get('/api/activity/session', async (req, res) => {
  const guildId = req.query.guild_id || '';
  try {
    const url = `${MUSICMAID_API_URL}/api/music/session${guildId ? `?guild_id=${encodeURIComponent(guildId)}` : ''}`;
    const botRes = await fetch(url, { headers: { Accept: 'application/json' } });
    const data = await botRes.json().catch(() => ({}));
    return res.json(data);
  } catch (err) {
    return res.status(502).json({
      success: false,
      error: { message: 'Could not connect to Rem MusicMaid core' }
    });
  }
});

app.get('/api/activity/queue', async (req, res) => {
  const guildId = req.query.guild_id || '';
  try {
    const url = `${MUSICMAID_API_URL}/api/music/queue${guildId ? `?guild_id=${encodeURIComponent(guildId)}` : ''}`;
    const botRes = await fetch(url, { headers: { Accept: 'application/json' } });
    const data = await botRes.json().catch(() => ({}));
    return res.json(data);
  } catch (err) {
    return res.status(502).json({ success: false, error: { message: 'Could not fetch queue' } });
  }
});

app.post('/api/activity/control', async (req, res) => {
  try {
    const botRes = await fetch(`${MUSICMAID_API_URL}/api/music/control`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(req.body || {}),
    });
    const data = await botRes.json().catch(() => ({}));
    
    // Broadcast playback change event to all users in this channel's WebSocket room
    const channelId = req.body.payload?.channel_id;
    if (channelId) {
      broadcastToRoom(channelId, { type: 'CONTROL_TRIGGERED', action: req.body.action, data });
    }
    return res.json(data);
  } catch (err) {
    return res.status(502).json({ success: false, error: { message: 'Control dispatch failed' } });
  }
});

app.post('/api/activity/enqueue', async (req, res) => {
  try {
    const botRes = await fetch(`${MUSICMAID_API_URL}/api/music/enqueue`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(req.body || {}),
    });
    const data = await botRes.json().catch(() => ({}));

    const channelId = req.body.channel_id;
    if (channelId) {
      broadcastToRoom(channelId, { type: 'TRACK_ENQUEUED', track: req.body });
    }
    return res.json(data);
  } catch (err) {
    return res.status(502).json({ success: false, error: { message: 'Failed to enqueue track' } });
  }
});

app.get('/api/activity/search', async (req, res) => {
  const q = req.query.q || '';
  if (!q.trim()) return res.json({ success: true, data: { tracks: [] } });

  try {
    const url = `${MUSICMAID_API_URL}/api/music/search?q=${encodeURIComponent(q)}`;
    const botRes = await fetch(url, { headers: { Accept: 'application/json' } });
    const data = await botRes.json().catch(() => ({}));
    return res.json(data);
  } catch (err) {
    return res.status(502).json({ success: false, error: { message: 'Search service unavailable' } });
  }
});

// =========================================================================
// 4. VOTE TO SKIP CONSENSUS LOGIC
// =========================================================================
app.post('/api/activity/vote-skip', (req, res) => {
  const { channel_id, user_id, guild_id } = req.body;
  if (!channel_id || !user_id) {
    return res.status(400).json({ success: false, message: 'channel_id and user_id required' });
  }

  const room = getOrCreateRoom(channel_id);
  room.skipVotes.add(String(user_id));

  const totalParticipants = Math.max(1, room.participants.size);
  const currentVotes = room.skipVotes.size;
  const neededVotes = Math.ceil(totalParticipants / 2);
  const passed = currentVotes >= neededVotes;

  broadcastToRoom(channel_id, {
    type: 'VOTE_SKIP_UPDATE',
    votes: currentVotes,
    needed: neededVotes,
    passed,
  });

  if (passed) {
    room.skipVotes.clear();
    // Dispatch SKIP command to MusicMaid
    fetch(`${MUSICMAID_API_URL}/api/music/control`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'SKIP', payload: { guild_id } }),
    }).catch(() => {});
  }

  return res.json({
    success: true,
    data: { votes: currentVotes, needed: neededVotes, passed }
  });
});

// =========================================================================
// 5. WEBSOCKET REAL-TIME CHANNEL SYNCHRONIZATION
// =========================================================================
const wss = new WebSocketServer({ server });

function broadcastToRoom(channelId, message) {
  const payload = JSON.stringify(message);
  wss.clients.forEach((client) => {
    if (client.readyState === WebSocket.OPEN && client.channelId === channelId) {
      client.send(payload);
    }
  });
}

wss.on('connection', (ws) => {
  ws.channelId = null;
  ws.userId = null;

  ws.on('message', (raw) => {
    try {
      const data = JSON.parse(raw);
      if (data.type === 'JOIN_ROOM') {
        const { channelId, user } = data;
        ws.channelId = channelId;
        ws.userId = user?.id;

        const room = getOrCreateRoom(channelId);
        if (user && user.id) {
          room.participants.set(user.id, user);
        }

        // Notify room of updated participant roster
        broadcastToRoom(channelId, {
          type: 'PARTICIPANTS_UPDATE',
          participants: Array.from(room.participants.values()),
        });
      }
    } catch (e) {
      console.warn('[Activity WS] Malformed message received:', e);
    }
  });

  ws.on('close', () => {
    if (ws.channelId && ws.userId) {
      const room = channelRooms.get(ws.channelId);
      if (room) {
        room.participants.delete(ws.userId);
        room.skipVotes.delete(ws.userId);
        broadcastToRoom(ws.channelId, {
          type: 'PARTICIPANTS_UPDATE',
          participants: Array.from(room.participants.values()),
        });
      }
    }
  });
});

server.listen(PORT, () => {
  console.log(`[Rem Activity Bridge] Server running on http://localhost:${PORT}`);
  console.log(`[Rem Activity Bridge] Bridging to MusicMaid on ${MUSICMAID_API_URL}`);
});

