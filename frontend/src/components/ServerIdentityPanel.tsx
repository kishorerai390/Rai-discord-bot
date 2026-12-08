import React, { useEffect, useState } from 'react';
import { RefreshCw, RotateCcw, Save, Shield, Upload, UserCheck } from 'lucide-react';
import { api } from '../api';

interface AuthorizedGuild {
  id: string;
  name: string;
  icon_url?: string | null;
  member_count?: number;
}

interface ServerIdentityData {
  guild_id: number | string;
  avatar_url?: string | null;
  default_avatar_url?: string | null;
  banner_url?: string | null;
  bio?: string | null;
  is_customized?: boolean;
  updated_by?: number | string | null;
  updated_at?: string | null;
}

interface Props {
  isAuthenticated: boolean;
  onLogin: () => void;
  notify: (msg: string, type?: 'success' | 'error' | 'info') => void;
}

export const ServerIdentityPanel: React.FC<Props> = ({ isAuthenticated, onLogin, notify }) => {
  const [guilds, setGuilds] = useState<AuthorizedGuild[]>([]);
  const [selectedGuildId, setSelectedGuildId] = useState<string>('');
  const [identity, setIdentity] = useState<ServerIdentityData | null>(null);
  const [loadingGuilds, setLoadingGuilds] = useState(false);
  const [loadingIdentity, setLoadingIdentity] = useState(false);
  const [saving, setSaving] = useState(false);

  const [avatarData, setAvatarData] = useState<string | null>(null);
  const [bannerData, setBannerData] = useState<string | null>(null);
  const [bio, setBio] = useState<string>('');

  const loadAuthorizedGuilds = async () => {
    if (!isAuthenticated) return;
    setLoadingGuilds(true);
    const res = await api.get('/api/identity/guilds');
    setLoadingGuilds(false);
    if (res.ok && res.data?.guilds) {
      const list: AuthorizedGuild[] = res.data.guilds;
      setGuilds(list);
      if (list.length > 0 && !selectedGuildId) {
        setSelectedGuildId(list[0].id);
      }
    }
  };

  const loadIdentity = async (guildId: string) => {
    if (!guildId || !isAuthenticated) return;
    setLoadingIdentity(true);
    const res = await api.get(`/api/identity?guild_id=${encodeURIComponent(guildId)}`);
    setLoadingIdentity(false);
    if (res.ok && res.data) {
      setIdentity(res.data);
      setBio(res.data.bio || '');
      setAvatarData(null);
      setBannerData(null);
    } else {
      notify(res.data?.error?.message || 'Failed to load server identity', 'error');
    }
  };

  useEffect(() => {
    loadAuthorizedGuilds();
  }, [isAuthenticated]);

  useEffect(() => {
    if (selectedGuildId) {
      loadIdentity(selectedGuildId);
    }
  }, [selectedGuildId]);

  const handleFileChange = (
    e: React.ChangeEvent<HTMLInputElement>,
    setter: (v: string | null) => void,
    label: string
  ) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {
      notify(`${label} exceeds 8 MB limit`, 'error');
      return;
    }
    const allowed = ['image/png', 'image/jpeg', 'image/gif', 'image/webp'];
    if (!allowed.includes(file.type)) {
      notify(`Unsupported ${label} format. Use PNG, JPG, GIF, or WEBP.`, 'error');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setter(reader.result);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSave = async () => {
    if (!selectedGuildId) return;
    setSaving(true);
    const payload: Record<string, any> = {
      guild_id: selectedGuildId,
      bio,
    };
    if (avatarData) payload.avatar_data = avatarData;
    if (bannerData) payload.banner_data = bannerData;

    const res = await api.post('/api/identity', payload);
    setSaving(false);
    if (res.ok && res.data) {
      setIdentity(res.data);
      setAvatarData(null);
      setBannerData(null);
      notify('Server identity updated and synced with Discord!', 'success');
    } else {
      notify(res.data?.error?.message || res.data?.error || 'Discord rejected the identity update', 'error');
    }
  };

  const handleReset = async () => {
    if (!selectedGuildId) return;
    setSaving(true);
    const res = await api.post('/api/identity/reset', { guild_id: selectedGuildId });
    setSaving(false);
    if (res.ok && res.data) {
      setIdentity(res.data);
      setBio(res.data.bio || '');
      setAvatarData(null);
      setBannerData(null);
      notify('Restored default Rem identity for this server.', 'info');
    } else {
      notify(res.data?.error?.message || res.data?.error || 'Reset failed', 'error');
    }
  };

  if (!isAuthenticated) {
    return (
      <section className="panel">
        <div className="section-top">
          <div>
            <div className="eyebrow">PER-SERVER BRANDING</div>
            <h3>Server Identity Manager</h3>
          </div>
        </div>
        <div style={{ marginTop: 20, padding: 24, borderRadius: 14, background: 'rgba(168,85,247,0.08)', border: '1px solid rgba(168,85,247,0.28)', textAlign: 'center' }}>
          <Shield size={28} color="#c084fc" style={{ margin: '0 auto 10px' }} />
          <p style={{ margin: '0 0 14px', color: '#e9d5ff', fontSize: 14 }}>
            Sign in with Discord to customize Rem&apos;s per-server avatar, banner, and bio for servers you manage.
          </p>
          <button type="button" className="primary-button" onClick={onLogin}>
            Login with Discord
          </button>
        </div>
      </section>
    );
  }

  const previewAvatar = avatarData || identity?.avatar_url || '/public/rem_avatar_static.png';
  const previewBanner = bannerData || identity?.banner_url || null;

  return (
    <section className="panel">
      <div className="section-top" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div className="eyebrow">PER-SERVER DYNAMIC IDENTITY</div>
          <h3>Server Identity Manager</h3>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <select
            value={selectedGuildId}
            onChange={(e) => setSelectedGuildId(e.target.value)}
            disabled={loadingGuilds || guilds.length === 0}
            style={{
              background: '#131122',
              color: '#f4f4f5',
              border: '1px solid rgba(168,85,247,0.35)',
              borderRadius: 10,
              padding: '8px 12px',
              fontSize: 13,
            }}
          >
            {guilds.length === 0 ? (
              <option value="">No authorized servers found</option>
            ) : (
              guilds.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))
            )}
          </select>
          <button
            type="button"
            className="secondary-button"
            onClick={() => selectedGuildId && loadIdentity(selectedGuildId)}
            disabled={!selectedGuildId || loadingIdentity}
            title="Refresh from backend (syncs Discord /identity changes)"
            style={{ padding: '8px 12px', display: 'inline-flex', alignItems: 'center', gap: 6 }}
          >
            <RefreshCw size={14} />
            <span>Sync</span>
          </button>
        </div>
      </div>

      {guilds.length === 0 && !loadingGuilds ? (
        <div style={{ marginTop: 18, padding: 20, borderRadius: 12, background: 'rgba(255,255,255,0.03)', color: '#a1a1aa', fontSize: 13 }}>
          You need <strong>Server Owner</strong>, <strong>Administrator</strong>, or <strong>Manage Server</strong> permissions in a server where Rem is present.
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 20, marginTop: 18 }}>
          {/* Live Preview Card */}
          <div style={{ borderRadius: 14, overflow: 'hidden', background: '#110f1d', border: '1px solid rgba(255,255,255,0.08)' }}>
            <div
              style={{
                height: 110,
                background: previewBanner
                  ? `url(${previewBanner}) center/cover no-repeat`
                  : 'linear-gradient(135deg, #6b21a8, #ec4899)',
              }}
            />
            <div style={{ padding: '0 18px 18px', marginTop: -34 }}>
              <img
                src={previewAvatar}
                alt="Rem Server Avatar"
                style={{
                  width: 68,
                  height: 68,
                  borderRadius: '50%',
                  objectFit: 'cover',
                  border: '4px solid #110f1d',
                  background: '#1e1b2e',
                }}
              />
              <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', gap: 8 }}>
                <strong style={{ fontSize: 16, color: '#fff' }}>Rem</strong>
                <span style={{ fontSize: 10, padding: '2px 7px', borderRadius: 999, background: identity?.is_customized ? 'rgba(168,85,247,0.25)' : 'rgba(255,255,255,0.08)', color: '#e9d5ff' }}>
                  {identity?.is_customized ? 'Customized' : 'Default'}
                </span>
              </div>
              <p style={{ margin: '8px 0 0', fontSize: 13, color: '#d4d4d8', minHeight: 36 }}>
                {bio || 'Using default global Rem bio.'}
              </p>
              {identity?.updated_at && (
                <div style={{ marginTop: 12, fontSize: 11, color: '#a1a1aa' }}>
                  Last updated: {new Date(identity.updated_at).toLocaleString()}
                </div>
              )}
            </div>
          </div>

          {/* Controls */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14, padding: 18, borderRadius: 14, background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)' }}>
            <div>
              <label style={{ display: 'block', fontSize: 12, color: '#c4b5fd', marginBottom: 6 }}>
                Server Avatar (PNG, JPG, GIF, WEBP • max 8 MB)
              </label>
              <label className="secondary-button" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, cursor: 'pointer', padding: '8px 14px', fontSize: 12 }}>
                <Upload size={14} />
                <span>{avatarData ? 'Avatar ready to save' : 'Choose Avatar Image'}</span>
                <input type="file" accept="image/png,image/jpeg,image/gif,image/webp" onChange={(e) => handleFileChange(e, setAvatarData, 'Avatar')} style={{ display: 'none' }} />
              </label>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 12, color: '#c4b5fd', marginBottom: 6 }}>
                Server Banner (where supported by Discord • max 8 MB)
              </label>
              <label className="secondary-button" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, cursor: 'pointer', padding: '8px 14px', fontSize: 12 }}>
                <Upload size={14} />
                <span>{bannerData ? 'Banner ready to save' : 'Choose Banner Image'}</span>
                <input type="file" accept="image/png,image/jpeg,image/gif,image/webp" onChange={(e) => handleFileChange(e, setBannerData, 'Banner')} style={{ display: 'none' }} />
              </label>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 12, color: '#c4b5fd', marginBottom: 6 }}>
                Server Bio ({bio.length}/190)
              </label>
              <textarea
                value={bio}
                maxLength={190}
                rows={3}
                placeholder="Customize Rem's bio for this server..."
                onChange={(e) => setBio(e.target.value)}
                style={{
                  width: '100%',
                  background: '#131122',
                  color: '#fff',
                  border: '1px solid rgba(255,255,255,0.12)',
                  borderRadius: 10,
                  padding: 10,
                  fontSize: 13,
                  resize: 'vertical',
                }}
              />
            </div>

            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 4 }}>
              <button
                type="button"
                className="primary-button"
                disabled={saving || !selectedGuildId}
                onClick={handleSave}
                style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '9px 16px', fontSize: 13 }}
              >
                <Save size={14} />
                <span>{saving ? 'Saving...' : 'Save Identity'}</span>
              </button>
              <button
                type="button"
                className="secondary-button"
                disabled={saving || !selectedGuildId}
                onClick={handleReset}
                style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '9px 16px', fontSize: 13, color: '#fca5a5', borderColor: 'rgba(248,113,113,0.35)' }}
              >
                <RotateCcw size={14} />
                <span>Reset to Default</span>
              </button>
            </div>
            <div style={{ fontSize: 11, color: '#71717a', display: 'flex', alignItems: 'center', gap: 6 }}>
              <UserCheck size={12} />
              <span>Changes apply only to the selected server and sync with /identity commands.</span>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
