/**
 * Voicelink – player.js
 * Real-time music player controller via WebSocket
 */

(function () {
  'use strict';

  // ── State ──────────────────────────────────────────────────────
  let ws = null;
  let reconnectTimer = null;
  let progressInterval = null;
  let positionMs = 0;
  let durationMs = 0;
  let isPlaying = false;

  // ── DOM refs ───────────────────────────────────────────────────
  const $  = id => document.getElementById(id);
  const $$ = sel => document.querySelectorAll(sel);

  const dom = {
    wsDot:       $('ws-dot'),
    wsLabel:     $('ws-label'),
    guildSelect: $('guild-select'),
    playBtn:     $('play-btn'),
    playIcon:    $('play-icon'),
    prevBtn:     $('prev-btn'),
    nextBtn:     $('next-btn'),
    shuffleBtn:  $('shuffle-btn'),
    loopBtn:     $('loop-btn'),
    likeBtn:     $('like-btn'),
    trackTitle:  $('track-title'),
    trackAuthor: $('track-author'),
    trackArt:    $('track-art'),
    artPlaceholder: $('art-placeholder'),
    progressFill:   $('progress-fill'),
    progressBar:    $('progress-bar'),
    positionDisplay: $('position-display'),
    durationDisplay: $('duration-display'),
    volumeSlider:    $('volume-slider'),
    volumeSliderMob: $('volume-slider-mobile'),
    volumeDisplay:   $('volume-display'),
    queueList:   $('queue-list'),
    queueCount:  $('queue-count'),
    addInput:    $('add-track-input'),
    addBtn:      $('add-track-btn'),
    clearBtn:    $('clear-queue-btn'),
    filterBtns:  $$('.filter-btn'),
  };

  // ── Toast helper ────────────────────────────────────────────────
  function toast(msg, type = 'info') {
    let container = document.querySelector('.toast-container');
    if (!container) {
      container = document.createElement('div');
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    const el = document.createElement('div');
    el.className = `toast-item ${type}`;
    const icon = type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : 'fa-info-circle';
    el.innerHTML = `<i class="fa-solid ${icon}"></i><span>${msg}</span>`;
    container.appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }, 3000);
  }

  // ── Time formatting ────────────────────────────────────────────
  function msToTime(ms) {
    const s = Math.floor(ms / 1000);
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m}:${sec.toString().padStart(2, '0')}`;
  }

  // ── Progress ticker ────────────────────────────────────────────
  function startProgressTicker() {
    clearInterval(progressInterval);
    if (!isPlaying || durationMs <= 0) return;
    progressInterval = setInterval(() => {
      positionMs = Math.min(positionMs + 1000, durationMs);
      const pct = (positionMs / durationMs) * 100;
      if (dom.progressFill) dom.progressFill.style.width = `${pct}%`;
      if (dom.positionDisplay) dom.positionDisplay.textContent = msToTime(positionMs);
      updateActiveLyric(positionMs);
      if (positionMs >= durationMs) clearInterval(progressInterval);
    }, 1000);
  }

  // ── WebSocket ──────────────────────────────────────────────────
  function connect(guildId) {
    if (ws) ws.close();
    if (!guildId) { setWsStatus('disconnected'); return; }

    const protocol = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${protocol}://${location.host}/ws/player/${guildId}`);

    ws.onopen = () => {
      setWsStatus('connected');
      clearTimeout(reconnectTimer);
      toast('Connected to player', 'success');
    };

    ws.onmessage = (e) => {
      try { handleMessage(JSON.parse(e.data)); }
      catch { console.warn('WS parse error', e.data); }
    };

    ws.onclose = () => {
      setWsStatus('disconnected');
      reconnectTimer = setTimeout(() => connect(guildId), 5000);
    };

    ws.onerror = () => setWsStatus('error');
  }

  function setWsStatus(status) {
    if (!dom.wsDot || !dom.wsLabel) return;
    const map = {
      connected:    ['bg-green-500',  'Connected'],
      disconnected: ['bg-slate-500',  'Disconnected'],
      error:        ['bg-red-500',    'Error'],
    };
    const [color, label] = map[status] || map.disconnected;
    dom.wsDot.className   = `w-1.5 h-1.5 rounded-full ${color}`;
    dom.wsLabel.textContent = label;
  }

  function send(action, data = {}) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      toast('Not connected to player', 'error');
      return;
    }
    ws.send(JSON.stringify({ action, ...data }));
  }

  // ── Message handler ────────────────────────────────────────────
  function handleMessage(msg) {
    switch (msg.type) {
      case 'state':        updateFullState(msg.data); break;
      case 'track_start':  onTrackStart(msg.data);    break;
      case 'track_end':    onTrackEnd();               break;
      case 'queue':        updateQueue(msg.data);      break;
      case 'volume':       updateVolume(msg.data.volume); break;
      case 'filter':       updateFilter(msg.data);     break;
      case 'jam_reaction': triggerFloatingReaction(msg.emoji, msg.user); break;
      case 'error':        toast(msg.message, 'error'); break;
    }
  }

  function updateFullState(state) {
    isPlaying  = state.is_playing;
    positionMs = state.position;
    durationMs = state.duration;
    updatePlayBtn(isPlaying);
    updateTrack(state.current_track);
    updateQueue(state.queue);
    updateVolume(state.volume);
    updateShuffleLoop(state.shuffle, state.loop);
    startProgressTicker();
  }

  function onTrackStart(track) {
    isPlaying = true;
    positionMs = 0;
    durationMs = track.duration_ms;
    updatePlayBtn(true);
    updateTrack(track);
    startProgressTicker();
    toast(`▶ ${track.title}`, 'info');
  }

  function onTrackEnd() {
    isPlaying = false;
    updatePlayBtn(false);
    clearInterval(progressInterval);
  }

  function updateTrack(track) {
    if (!track) return;
    durationMs = track.duration_ms || 0;
    if (dom.trackTitle)  dom.trackTitle.textContent  = track.title  || 'Unknown';
    if (dom.trackAuthor) dom.trackAuthor.textContent = track.author || '';
    if (dom.durationDisplay) dom.durationDisplay.textContent = msToTime(durationMs);
    if (dom.trackArt) {
      if (track.thumbnail) {
        dom.trackArt.src = track.thumbnail;
        dom.trackArt.classList.remove('hidden');
        dom.artPlaceholder?.classList.add('hidden');
      } else {
        dom.trackArt.classList.add('hidden');
        dom.artPlaceholder?.classList.remove('hidden');
      }
    }
  }

  function updatePlayBtn(playing) {
    if (!dom.playIcon) return;
    dom.playIcon.className = `fa-solid ${playing ? 'fa-pause' : 'fa-play'} text-xl`;
  }

  function updateVolume(vol) {
    if (dom.volumeSlider)    dom.volumeSlider.value    = vol;
    if (dom.volumeSliderMob) dom.volumeSliderMob.value = vol;
    if (dom.volumeDisplay)   dom.volumeDisplay.textContent = `${vol}%`;
  }

  function updateShuffleLoop(shuffle, loop) {
    dom.shuffleBtn?.classList.toggle('text-brand-400', shuffle);
    dom.shuffleBtn?.classList.toggle('text-slate-500', !shuffle);
    dom.loopBtn?.classList.toggle('text-brand-400', loop);
    dom.loopBtn?.classList.toggle('text-slate-500', !loop);
  }

  function updateFilter({ filter, active }) {
    document.querySelectorAll(`.filter-btn[data-filter="${filter}"]`).forEach(btn => {
      btn.classList.toggle('active', active);
    });
  }

  // ── Queue rendering ────────────────────────────────────────────
  function updateQueue(queue = []) {
    if (!dom.queueList) return;
    if (dom.queueCount) {
      dom.queueCount.textContent = `${queue.length} track${queue.length !== 1 ? 's' : ''}`;
    }
    if (queue.length === 0) {
      dom.queueList.innerHTML = `
        <div id="empty-queue" class="flex flex-col items-center justify-center py-16 text-center text-slate-600">
          <i class="fa-solid fa-music text-4xl mb-3 opacity-20"></i>
          <p class="font-medium text-slate-500">The queue is empty</p>
          <p class="text-xs mt-1">Add a song above or use /play in Discord</p>
        </div>`;
      return;
    }
    dom.queueList.innerHTML = queue.map((t, i) => `
      <div class="queue-item group flex items-center gap-3 p-3 rounded-xl hover:bg-surface-300 transition-all duration-150 cursor-grab"
           data-index="${i}" data-id="${t.id}">
        <div class="flex-shrink-0 text-slate-600 group-hover:text-slate-400 transition opacity-0 group-hover:opacity-100">
          <i class="fa-solid fa-grip-vertical text-xs"></i>
        </div>
        <span class="flex-shrink-0 text-xs text-slate-600 w-5 text-center">${i + 1}</span>
        <div class="flex-shrink-0 w-9 h-9 rounded-lg bg-surface-400 overflow-hidden">
          ${t.thumbnail ? `<img src="${t.thumbnail}" alt="" class="w-full h-full object-cover" />` : '<div class="w-full h-full flex items-center justify-center"><i class="fa-solid fa-music text-slate-600 text-xs"></i></div>'}
        </div>
        <div class="flex-1 min-w-0">
          <p class="text-sm text-white truncate font-medium">${escHtml(t.title)}</p>
          <p class="text-xs text-slate-500 truncate">${escHtml(t.author)} · ${t.duration}</p>
        </div>
        <div class="flex-shrink-0 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition">
          <button class="bump-track-btn btn btn-xs btn-ghost text-slate-500 hover:text-purple-400" data-index="${i}" title="Upvote / Bump to top">
            <i class="fa-solid fa-rocket text-xs"></i>
          </button>
          <button class="play-track-btn btn btn-xs btn-ghost text-slate-500 hover:text-white" data-index="${i}" title="Play now">
            <i class="fa-solid fa-play text-xs"></i>
          </button>
          <button class="remove-track-btn btn btn-xs btn-ghost text-slate-500 hover:text-red-400" data-index="${i}" title="Remove">
            <i class="fa-solid fa-xmark text-xs"></i>
          </button>
        </div>
      </div>`).join('');

    initSortable();
    dom.queueList.querySelectorAll('.bump-track-btn').forEach(btn =>
      btn.addEventListener('click', async () => {
        const idx = +btn.dataset.index;
        const res = await dispatchAction('BUMP_TRACK', { index: idx });
        if (res && res.status !== 'error') toast(res.message || 'Track bumped to top! 🚀', 'success');
      }));
    dom.queueList.querySelectorAll('.play-track-btn').forEach(btn =>
      btn.addEventListener('click', () => send('skip_to', { index: +btn.dataset.index })));
    dom.queueList.querySelectorAll('.remove-track-btn').forEach(btn =>
      btn.addEventListener('click', () => send('remove', { index: +btn.dataset.index })));
  }

  function escHtml(str) {
    return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }

  // ── Sortable queue ─────────────────────────────────────────────
  let sortable = null;
  function initSortable() {
    if (sortable) sortable.destroy();
    if (!dom.queueList || !window.Sortable) return;
    sortable = Sortable.create(dom.queueList, {
      animation: 150,
      ghostClass: 'sortable-ghost',
      chosenClass: 'sortable-chosen',
      handle: '.fa-grip-vertical',
      onEnd: (evt) => {
        send('move', { from: evt.oldIndex, to: evt.newIndex });
      },
    });
  }

  // ── Progress bar seek ──────────────────────────────────────────
  dom.progressBar?.addEventListener('click', (e) => {
    const rect = dom.progressBar.getBoundingClientRect();
    const pct  = (e.clientX - rect.left) / rect.width;
    const pos  = Math.floor(pct * durationMs);
    send('seek', { position: pos });
    positionMs = pos;
    if (dom.progressFill) dom.progressFill.style.width = `${pct * 100}%`;
    if (dom.positionDisplay) dom.positionDisplay.textContent = msToTime(pos);
  });

  // ── Button events ──────────────────────────────────────────────
  dom.playBtn?.addEventListener('click',    () => send('pause_resume'));
  dom.prevBtn?.addEventListener('click',    () => send('previous'));
  dom.nextBtn?.addEventListener('click',    () => send('skip'));
  dom.shuffleBtn?.addEventListener('click', () => send('shuffle'));
  dom.loopBtn?.addEventListener('click',    () => send('loop'));
  dom.clearBtn?.addEventListener('click',   () => { if (confirm('Clear the entire queue?')) send('clear'); });

  dom.likeBtn?.addEventListener('click', () => {
    send('like');
    const icon = dom.likeBtn.querySelector('i');
    if (icon) {
      icon.className = icon.className.includes('fa-regular')
        ? 'fa-solid fa-heart text-red-400'
        : 'fa-regular fa-heart';
    }
  });

  // Volume
  function onVolume(val) { send('volume', { value: +val }); updateVolume(val); }
  dom.volumeSlider?.addEventListener('input',    e => onVolume(e.target.value));
  dom.volumeSliderMob?.addEventListener('input', e => onVolume(e.target.value));

  // Add track
  function addTrack() {
    const query = dom.addInput?.value.trim();
    if (!query) return;
    send('play', { query });
    dom.addInput.value = '';
    toast('Adding to queue…', 'info');
  }
  dom.addBtn?.addEventListener('click', addTrack);
  dom.addInput?.addEventListener('keydown', e => { if (e.key === 'Enter') addTrack(); });

  // Filters
  dom.filterBtns?.forEach(btn =>
    btn.addEventListener('click', () => send('filter', { filter: btn.dataset.filter })));

  // Guild select
  dom.guildSelect?.addEventListener('change', () => {
    const id = dom.guildSelect.value;
    if (id) {
      history.replaceState({}, '', `?guild=${id}`);
      connect(id);
    }
  });

  // ── Dispatch Action via REST API ──────────────────────────────
  async function dispatchAction(action, payload = {}) {
    const activeGuild = guildId || (dom.guildSelect?.value ?? '');
    try {
      const resp = await fetch('/api/music/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, guild_id: activeGuild, ...payload })
      });
      const data = await resp.json();
      if (!resp.ok || data.status === 'error') {
        toast(data.message || 'Action failed', 'error');
        return null;
      }
      return data;
    } catch (e) {
      console.error('API action error:', e);
      return null;
    }
  }

  // ── Lyrics & Karaoke ───────────────────────────────────────────
  let currentLyrics = [];
  let isSynced = false;

  const queueTabBtn = $('tab-btn-queue');
  const lyricsTabBtn = $('tab-btn-lyrics');
  const queueList = $('queue-list');
  const lyricsView = $('lyrics-view');
  const addTrackContainer = $('add-track-container');

  function showQueueTab() {
    queueTabBtn?.classList.add('text-white', 'border-b-2', 'border-brand-500');
    queueTabBtn?.classList.remove('text-slate-400');
    lyricsTabBtn?.classList.remove('text-white', 'border-b-2', 'border-brand-500');
    lyricsTabBtn?.classList.add('text-slate-400');
    queueList?.classList.remove('hidden');
    addTrackContainer?.classList.remove('hidden');
    lyricsView?.classList.add('hidden');
    lyricsView?.classList.remove('flex');
  }

  function showLyricsTab() {
    lyricsTabBtn?.classList.add('text-white', 'border-b-2', 'border-brand-500');
    lyricsTabBtn?.classList.remove('text-slate-400');
    queueTabBtn?.classList.remove('text-white', 'border-b-2', 'border-brand-500');
    queueTabBtn?.classList.add('text-slate-400');
    queueList?.classList.add('hidden');
    addTrackContainer?.classList.add('hidden');
    lyricsView?.classList.remove('hidden');
    lyricsView?.classList.add('flex');
    loadLyrics();
  }

  queueTabBtn?.addEventListener('click', showQueueTab);
  lyricsTabBtn?.addEventListener('click', showLyricsTab);

  async function loadLyrics() {
    const loadingEl = $('lyrics-loading');
    const contentEl = $('lyrics-content');
    if (!loadingEl || !contentEl) return;
    loadingEl.classList.remove('hidden');
    contentEl.classList.add('hidden');
    contentEl.innerHTML = '';

    const res = await dispatchAction('GET_LYRICS');
    loadingEl.classList.add('hidden');
    contentEl.classList.remove('hidden');

    if (!res || !res.data) {
      contentEl.innerHTML = '<p class="text-slate-500 italic">No lyrics found for this track.</p>';
      return;
    }

    const { synced, cues, plain, title } = res.data;
    isSynced = synced;
    currentLyrics = cues || [];

    if (synced && currentLyrics.length > 0) {
      contentEl.innerHTML = currentLyrics.map((cue, idx) =>
        `<div class="lyric-line py-1 transition-all duration-200" id="lyric-${idx}" data-time="${cue.time}">
          ${cue.text}
        </div>`
      ).join('');
      updateActiveLyric(positionMs);
    } else if (plain) {
      contentEl.innerHTML = `<pre class="text-slate-400 whitespace-pre-wrap font-sans text-sm leading-relaxed">${plain}</pre>`;
    } else {
      contentEl.innerHTML = '<p class="text-slate-500 italic">No lyrics available.</p>';
    }
  }

  function updateActiveLyric(pos) {
    if (!isSynced || currentLyrics.length === 0) return;
    let activeIdx = -1;
    for (let i = 0; i < currentLyrics.length; i++) {
      if (pos >= currentLyrics[i].time) {
        activeIdx = i;
      } else {
        break;
      }
    }
    const lines = document.querySelectorAll('.lyric-line');
    lines.forEach((line, idx) => {
      if (idx === activeIdx) {
        line.classList.add('active');
        line.scrollIntoView({ behavior: 'smooth', block: 'center' });
      } else {
        line.classList.remove('active');
      }
    });
  }

  // ── 10-Band Studio Equalizer ───────────────────────────────────
  const eqSliders = $$('.eq-slider');
  let eqDebounceTimer = null;

  function getEQBands() {
    const bands = [];
    eqSliders.forEach(slider => {
      bands.push([parseInt(slider.dataset.band, 10), parseFloat(slider.value) / 10.0]);
    });
    return bands;
  }

  function sendEQ() {
    clearTimeout(eqDebounceTimer);
    eqDebounceTimer = setTimeout(() => {
      const bands = getEQBands();
      dispatchAction('SET_EQ', { bands });
    }, 250);
  }

  eqSliders.forEach(slider => {
    slider.addEventListener('input', e => {
      const valSpan = $(`eq-val-${e.target.dataset.band}`);
      if (valSpan) valSpan.textContent = `${e.target.value > 0 ? '+' : ''}${e.target.value}dB`;
      sendEQ();
    });
  });

  const eqPresets = {
    bass:  [6, 5, 4, 2, 0, 0, 0, 0, 0, 0],
    vocal: [0, 0, 0, 2, 4, 5, 4, 2, 0, 0],
    flat:  [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
  };

  function applyEQPreset(name) {
    const vals = eqPresets[name];
    if (!vals) return;
    eqSliders.forEach((slider, idx) => {
      slider.value = vals[idx];
      const valSpan = $(`eq-val-${idx}`);
      if (valSpan) valSpan.textContent = `${vals[idx] > 0 ? '+' : ''}${vals[idx]}dB`;
    });
    sendEQ();
    toast(`${name.toUpperCase()} EQ preset applied`, 'info');
  }

  $('eq-preset-bass')?.addEventListener('click', () => applyEQPreset('bass'));
  $('eq-preset-vocal')?.addEventListener('click', () => applyEQPreset('vocal'));
  $('eq-preset-flat')?.addEventListener('click', () => applyEQPreset('flat'));

  // ── ✨ AI Vibe Studio ──────────────────────────────────────────
  const vibeInput = $('vibe-studio-input');
  const vibeBtn = $('vibe-studio-btn');

  async function submitVibeStudio() {
    const prompt = vibeInput?.value.trim();
    if (!prompt) {
      toast('Please enter a vibe prompt!', 'warning');
      return;
    }
    toast(`✨ Generating vibe session for "${prompt}"...`, 'info');
    if (vibeBtn) vibeBtn.disabled = true;
    const res = await dispatchAction('VIBE_STUDIO', { prompt });
    if (vibeBtn) vibeBtn.disabled = false;
    if (res && res.status !== 'error') {
      if (vibeInput) vibeInput.value = '';
      toast(`✨ ${res.message || '15 vibe tracks added to queue!'}`, 'success');
    }
  }

  vibeBtn?.addEventListener('click', submitVibeStudio);
  vibeInput?.addEventListener('keydown', e => { if (e.key === 'Enter') submitVibeStudio(); });

  // ── 🎨 Canvas Audio Spectrum Visualizer ────────────────────────
  const visualizerCanvas = $('audio-visualizer');
  const visualizerCtx = visualizerCanvas ? visualizerCanvas.getContext('2d') : null;

  function renderVisualizer() {
    if (!visualizerCanvas || !visualizerCtx) return;
    const width = visualizerCanvas.clientWidth || 300;
    const height = visualizerCanvas.clientHeight || 56;
    if (visualizerCanvas.width !== width || visualizerCanvas.height !== height) {
      visualizerCanvas.width = width;
      visualizerCanvas.height = height;
    }

    visualizerCtx.clearRect(0, 0, width, height);

    const barCount = 36;
    const barWidth = Math.max(3, (width - (barCount * 3)) / barCount);
    const now = Date.now() / 1000;

    for (let i = 0; i < barCount; i++) {
      let amp = 0.08;
      if (isPlaying) {
        const wave1 = Math.sin(now * 4 + i * 0.35) * 0.35;
        const wave2 = Math.cos(now * 7 - i * 0.22) * 0.25;
        const wave3 = Math.sin(now * 2 + i * 0.12) * 0.30;
        amp = Math.max(0.08, Math.min(0.95, (wave1 + wave2 + wave3 + 0.6) * 0.65));
      }
      const barHeight = Math.max(4, height * amp);
      const x = i * (barWidth + 3) + 2;
      const y = height - barHeight;

      const grad = visualizerCtx.createLinearGradient(0, height, 0, 0);
      grad.addColorStop(0, '#9333ea');
      grad.addColorStop(0.5, '#3b82f6');
      grad.addColorStop(1, '#ec4899');

      visualizerCtx.fillStyle = grad;
      visualizerCtx.beginPath();
      if (visualizerCtx.roundRect) {
        visualizerCtx.roundRect(x, y, barWidth, barHeight, [3, 3, 0, 0]);
      } else {
        visualizerCtx.rect(x, y, barWidth, barHeight);
      }
      visualizerCtx.fill();
    }

    requestAnimationFrame(renderVisualizer);
  }

  if (visualizerCanvas) {
    requestAnimationFrame(renderVisualizer);
  }

  // ── 🤝 Collaborative Jam Reactions ─────────────────────────────
  function triggerFloatingReaction(emoji, user) {
    const container = $('reactions-container');
    if (!container) return;
    const el = document.createElement('div');
    el.className = 'floating-reaction';
    el.textContent = emoji;
    const startX = Math.random() * (window.innerWidth - 80) + 40;
    el.style.left = `${startX}px`;
    el.style.bottom = '80px';
    container.appendChild(el);
    setTimeout(() => el.remove(), 2900);
  }

  document.querySelectorAll('.jam-react-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const emoji = btn.dataset.emoji || '🔥';
      triggerFloatingReaction(emoji, 'You');
      send('jam_reaction', { emoji });
      dispatchAction('JAM_REACTION', { emoji });
    });
  });

  $('jam-share-btn')?.addEventListener('click', () => {
    const curGuild = guildId || (dom.guildSelect?.value ?? '');
    const curUrl = `${location.origin}/player?guild=${curGuild}&jam=1`;
    if (navigator.clipboard) {
      navigator.clipboard.writeText(curUrl).then(() => {
        toast('🤝 Jam Room link copied to clipboard! Share with friends!', 'success');
      }).catch(() => {
        prompt('Copy Jam Room link:', curUrl);
      });
    } else {
      prompt('Copy Jam Room link:', curUrl);
    }
  });

  // ── 🟢 Cluster Node Telemetry ───────────────────────────────────
  async function fetchNodeStatus() {
    try {
      const resp = await fetch('/api/music/nodes/status');
      if (resp.ok) {
        const json = await resp.json();
        const telemetry = json.data || [];
        const primary = telemetry.find(n => n.is_healthy && n.is_connected) || telemetry[0];
        if (primary && $('node-label')) {
          $('node-label').textContent = `${primary.identifier} (${primary.latency_ms || 25}ms)`;
          if ($('node-dot')) {
            $('node-dot').className = `w-1.5 h-1.5 rounded-full ${primary.is_healthy ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}`;
          }
        }
      }
    } catch (_) {}
  }
  fetchNodeStatus();
  setInterval(fetchNodeStatus, 30000);

  // ── 🌙 Sleep Timer ──────────────────────────────────────────────
  const sleepTimerBtn = $('sleep-timer-btn');
  const sleepTimerMenu = $('sleep-timer-menu');
  sleepTimerBtn?.addEventListener('click', (e) => {
    e.stopPropagation();
    sleepTimerMenu?.classList.toggle('hidden');
  });
  document.addEventListener('click', () => sleepTimerMenu?.classList.add('hidden'));

  document.querySelectorAll('.sleep-opt').forEach(opt => {
    opt.addEventListener('click', async (e) => {
      e.stopPropagation();
      sleepTimerMenu?.classList.add('hidden');
      const mins = parseInt(opt.dataset.mins, 10);
      const curGuild = guildId || (dom.guildSelect?.value ?? '');
      try {
        const resp = await fetch('/api/music/sleep-timer', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ guild_id: curGuild, minutes: mins })
        });
        if (mins > 0) {
          toast(`🌙 Sleep timer set for ${mins} minutes`, 'info');
          if ($('sleep-timer-label')) $('sleep-timer-label').textContent = `${mins}m Timer`;
        } else {
          toast('🌙 Sleep timer canceled', 'info');
          if ($('sleep-timer-label')) $('sleep-timer-label').textContent = 'Sleep Timer';
        }
      } catch (err) {
        toast('Failed to set sleep timer', 'error');
      }
    });
  });

  // ── Init ───────────────────────────────────────────────────────
  const guildId = new URLSearchParams(location.search).get('guild') || (dom.guildSelect?.value ?? '');
  if (guildId) connect(guildId);

})();

