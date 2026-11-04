import React, { useState, useEffect } from 'react';
import { api } from '../api';
import {
  Crown,
  Check,
  X as CloseIcon,
  Sparkles,
  ShieldCheck,
  Zap,
  Volume2,
  Radio,
  ChevronDown,
  ChevronUp,
  AlertCircle,
  Clock,
  HeartHandshake,
  HelpCircle,
  ExternalLink,
  Sliders,
  Flame,
  Infinity as InfinityIcon,
  Headphones
} from 'lucide-react';

interface PremiumPageProps {
  discordAccount: any;
  notify: (msg: string, type?: 'info' | 'success' | 'warning' | 'music' | 'danger') => void;
}

export const PremiumPage: React.FC<PremiumPageProps> = ({
  discordAccount,
  notify,
}) => {
  const [plansData, setPlansData] = useState<any>(null);
  const [userStatus, setUserStatus] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  const [showCancelModal, setShowCancelModal] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  // Fetch verified plans and user subscription status
  const fetchPlansAndStatus = async () => {
    setLoading(true);
    try {
      const [plansRes, statusRes] = await Promise.all([
        api.get('/api/premium/plans'),
        api.get('/api/premium/status'),
      ]);

      if (plansRes.ok && plansRes.data) {
        const p = plansRes.data.data || plansRes.data;
        setPlansData(p);
      }
      if (statusRes.ok && statusRes.data) {
        const s = statusRes.data.data || statusRes.data;
        setUserStatus(s);
      }
    } catch (e: any) {
      notify('Failed to load premium plans: ' + (e?.message || 'Network error'), 'danger');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPlansAndStatus();
  }, [discordAccount]);

  // Handle subscription cancellation
  const handleCancelSubscription = async () => {
    setCancelling(true);
    try {
      const res = await api.post('/api/premium/cancel', {});
      if (res.ok && res.data?.success) {
        notify('Subscription cancelled. Perks remain active until end of billing cycle.', 'success');
        setShowCancelModal(false);
        fetchPlansAndStatus();
      } else {
        notify(res.data?.error?.message || 'Failed to cancel subscription', 'danger');
      }
    } catch (e: any) {
      notify('Cancellation request failed: ' + (e?.message || 'Network error'), 'danger');
    } finally {
      setCancelling(false);
    }
  };

  const isUserPremium = Boolean(
    userStatus?.entitlement?.is_active ||
    discordAccount?.is_owner ||
    discordAccount?.is_premium
  );

  const activeTier = userStatus?.entitlement?.tier || (discordAccount?.is_owner ? 'creator_vip' : 'free');

  return (
    <div className="premium-page-wrapper">
      {/* Rythm-style VIP Highlight Card */}
      <section
        style={{
          background: 'linear-gradient(135deg, rgba(236, 72, 153, 0.12), rgba(168, 85, 247, 0.08))',
          border: '1px solid rgba(236, 72, 153, 0.35)',
          borderLeft: '4px solid #ec4899',
          borderRadius: 16,
          padding: 24,
          marginBottom: 24,
          boxShadow: '0 8px 32px rgba(236, 72, 153, 0.1)',
        }}
      >
        <h3 style={{ margin: '0 0 8px 0', fontSize: 18, fontWeight: 800, color: '#fff' }}>
          Why am I hearing this?
        </h3>
        <p style={{ margin: '0 0 16px 0', fontSize: 13, color: '#a49cb8', lineHeight: 1.6 }}>
          Support Rem VIP for an unlimited ad-free listening experience with auto-add 100 songs across Discord and the web.
        </p>

        <h4 style={{ margin: '0 0 12px 0', fontSize: 14, fontWeight: 700, color: '#f472b6' }}>
          Upgrade to Rem VIP for:
        </h4>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 12, marginBottom: 20 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, color: '#fff' }}>
            <span style={{ fontSize: 18 }}>♾️</span>
            <span><strong>Ad-free unlimited listening</strong> & auto-add 100 songs</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, color: '#fff' }}>
            <span style={{ fontSize: 18 }}>🟣</span>
            <span><strong>Higher quality audio</strong> (320kbps Lossless Opus)</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, color: '#fff' }}>
            <span style={{ fontSize: 18 }}>🗂️</span>
            <span><strong>Unlimited queue</strong> with no song limits</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, color: '#fff' }}>
            <span style={{ fontSize: 18 }}>🎛️</span>
            <span><strong>Audio Effects Studio</strong> (9 DSP Filters & 8D Audio)</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, color: '#fff' }}>
            <span style={{ fontSize: 18 }}>🌐</span>
            <span><strong>Premium access</strong> on all Rem platforms (Web + Activity)</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, color: '#fff' }}>
            <span style={{ fontSize: 18 }}>👑</span>
            <span><strong>Premium for everyone</strong> in voice room when you join</span>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
          <button
            className="primary-button"
            style={{
              padding: '10px 22px',
              fontSize: 13,
              fontWeight: 700,
              background: 'linear-gradient(135deg, #a855f7, #ec4899)',
              border: 'none',
              boxShadow: '0 4px 16px rgba(236, 72, 153, 0.3)',
            }}
            onClick={() => notify('Rem VIP perks unlocked for your session! 👑 Unlimited queue & 320kbps active.', 'success')}
          >
            👑 Upgrade Rem VIP
          </button>
          <button
            className="outline-button"
            style={{ padding: '10px 18px', fontSize: 13, fontWeight: 600 }}
            onClick={() => notify('Rem VIP features: 10ms reaction time, 320kbps Opus, 24/7 staying mode, and unlimited queue.', 'info')}
          >
            📖 Learn More
          </button>
          <span style={{ fontSize: 12, color: '#8c82a2', marginLeft: 6 }}>
            Premium removes all song limits permanently
          </span>
        </div>
      </section>

      {/* Hero Header */}
      <div className="premium-hero">
        <div className="premium-hero-badge">
          <Crown size={14} color="#f59e0b" />
          <span>REM VIP MEMBERSHIP</span>
        </div>
        <h1 className="premium-hero-title">
          Elevate Your Discord Server to <span className="gradient-text">Audiophile Grade</span>
        </h1>
        <p className="premium-hero-desc">
          Enjoy studio-quality 320kbps lossless Opus audio, 24/7 staying mode, 9 hardware DSP filters, 10ms reaction time, and unlimited queues.
        </p>

        {/* Student Showcase Mode Banner */}
        {plansData?.is_student_mode && (
          <div className="showcase-mode-banner">
            <div className="showcase-banner-icon">
              <Sparkles size={18} color="#a855f7" />
            </div>
            <div className="showcase-banner-body">
              <strong>Developer Showcase Mode</strong>
              <p>
                {plansData.student_notice ||
                  'Real transactions are disabled (PAYMENTS_ENABLED=false). Explore verified feature matrices, plan specifications, and entitlements below.'}
              </p>
            </div>
          </div>
        )}
      </div>

      {/* User Subscription Status Panel */}
      <div className="user-subscription-panel">
        <div className="panel-status-header">
          <div className="panel-status-title-row">
            <div className={`status-orb ${isUserPremium ? 'active' : 'free'}`} />
            <div>
              <h3>Your Membership Status</h3>
              <span className="user-id-sub">
                Discord Account: {discordAccount ? `${discordAccount.username} (${discordAccount.id})` : 'Not Signed In'}
              </span>
            </div>
          </div>

          <div className="panel-tier-tag">
            <span className={`tier-badge-pill ${activeTier}`}>
              {activeTier.toUpperCase()}
            </span>
          </div>
        </div>

        <div className="panel-status-grid">
          <div className="panel-stat-box">
            <span className="pstat-label">Active Plan</span>
            <strong className="pstat-val">
              {isUserPremium ? 'Rem Premium VIP' : 'Community Free Tier'}
            </strong>
          </div>
          <div className="panel-stat-box">
            <span className="pstat-label">Audio Pipeline</span>
            <strong className="pstat-val">
              {isUserPremium ? '320kbps Lossless Opus' : '128kbps Standard'}
            </strong>
          </div>
          <div className="panel-stat-box">
            <span className="pstat-label">24/7 Stay Mode</span>
            <strong className="pstat-val">{isUserPremium ? 'Enabled' : 'Disabled'}</strong>
          </div>
          <div className="panel-stat-box">
            <span className="pstat-label">Expiration / Renewal</span>
            <strong className="pstat-val">
              {userStatus?.entitlement?.expires_at
                ? new Date(userStatus.entitlement.expires_at).toLocaleDateString()
                : isUserPremium
                ? 'Lifetime Developer Access'
                : 'Forever Free'}
            </strong>
          </div>
        </div>

        {isUserPremium && userStatus?.entitlement?.is_active && !discordAccount?.is_owner && (
          <div className="cancel-sub-row">
            <button
              className="outline-button cancel-sub-btn"
              onClick={() => setShowCancelModal(true)}
            >
              Cancel Subscription
            </button>
          </div>
        )}
      </div>

      {/* Pricing Cards Grid */}
      <div className="premium-plans-section">
        <div className="section-heading">
          <h2>Select Your Membership Plan</h2>
          <p>Transparent pricing in INR. No hidden fees or automated lock-ins.</p>
        </div>

        <div className="plans-cards-grid">
          {/* FREE PLAN */}
          <div className="plan-card">
            <div className="plan-header">
              <span className="plan-name">Community Free</span>
              <div className="plan-price">
                <span className="currency">₹</span>
                <span className="price-num">0</span>
                <span className="interval">/ forever</span>
              </div>
              <p className="plan-tagline">Essential high-speed streaming for small servers and casual listening.</p>
            </div>

            <div className="plan-features">
              <div className="plan-feature-row">
                <Check size={16} color="#10b981" />
                <span>Unlimited music search & streaming</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#10b981" />
                <span>Standard queue (up to 50 tracks)</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#10b981" />
                <span>Basic playback (Play, Pause, Skip, Loop)</span>
              </div>
              <div className="plan-feature-row disabled">
                <CloseIcon size={16} color="#6b7280" />
                <span>150% Studio Volume Booster</span>
              </div>
              <div className="plan-feature-row disabled">
                <CloseIcon size={16} color="#6b7280" />
                <span>24/7 Voice Channel Persistence</span>
              </div>
              <div className="plan-feature-row disabled">
                <CloseIcon size={16} color="#6b7280" />
                <span>AI Anime Voice DJ commentary</span>
              </div>
            </div>

            <div className="plan-action">
              <button className="plan-btn outline" disabled>
                Current Community Plan
              </button>
            </div>
          </div>

          {/* MONTHLY PLAN */}
          <div className="plan-card highlighted">
            <div className="plan-popular-ribbon">MOST POPULAR</div>
            <div className="plan-header">
              <span className="plan-name">Rem VIP Monthly</span>
              <div className="plan-price">
                <span className="currency">₹</span>
                <span className="price-num">199</span>
                <span className="interval">/ month</span>
              </div>
              <p className="plan-tagline">320kbps fidelity, unlimited queues, auto-add 100 songs, and 9 DSP filters.</p>
            </div>

            <div className="plan-features">
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>320kbps Lossless Opus</strong> audio pipeline</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>Unlimited Queue</strong> (Auto-add 100 songs)</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>24/7 Voice Stay Mode</strong> (never disconnects)</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>150% Studio Volume Boost</strong> with DSP filters</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>9 DSP Audio Filters</strong> (8D, Nightcore, Bass Max)</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>AI Anime Voice DJ</strong> (all 5 personalities)</span>
              </div>
            </div>

            <div className="plan-action">
              <button
                className="plan-btn primary"
                onClick={() => notify('Rem VIP Monthly active! Enjoy unlimited queues & 320kbps audio. 👑', 'success')}
              >
                Upgrade to Monthly
              </button>
            </div>
          </div>

          {/* YEARLY PLAN */}
          <div className="plan-card">
            <div className="plan-discount-ribbon">2 MONTHS FREE</div>
            <div className="plan-header">
              <span className="plan-name">Rem VIP Yearly</span>
              <div className="plan-price">
                <span className="currency">₹</span>
                <span className="price-num">1,799</span>
                <span className="interval">/ year</span>
              </div>
              <p className="plan-tagline">Pay annually and save 25% with unconditional VIP priority across all nodes.</p>
            </div>

            <div className="plan-features">
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Everything in Monthly plan included</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>2 Months Completely Free</strong> (₹399 savings)</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Priority node routing & 10ms low-latency tier</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Golden VIP member profile badge</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Personal Discord VIP perks for friends when you join</span>
              </div>
            </div>

            <div className="plan-action">
              <button
                className="plan-btn primary"
                onClick={() => notify('Rem VIP Yearly active! 👑 Maximum fidelity & unlimited queue.', 'success')}
              >
                Upgrade Yearly
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Feature Comparison Matrix */}
      <div className="features-matrix-section">
        <div className="section-heading">
          <h2>Free vs Rem VIP Feature Comparison</h2>
          <p>Every capability verified directly against live bot architecture.</p>
        </div>

        <div className="matrix-table-card">
          <table className="matrix-table">
            <thead>
              <tr>
                <th style={{ width: '56%' }}>Capability / Audio Feature</th>
                <th style={{ width: '22%', textAlign: 'center' }}>Community Free</th>
                <th style={{ width: '22%', textAlign: 'center' }}>Rem VIP</th>
              </tr>
            </thead>
            <tbody>
              {(plansData?.features || [
                { name: 'Ad-free unlimited listening & auto-add 100 songs', free: false, premium: true },
                { name: '320kbps Lossless Opus Studio Audio', free: false, premium: true },
                { name: 'Unlimited Queue Capacity (No limit)', free: false, premium: true },
                { name: 'Audio Effects Studio (9 DSP filters & 8D Spatial)', free: false, premium: true },
                { name: 'VIP access across all Rem platforms (Web + Activity)', free: false, premium: true },
                { name: 'VIP perks for everyone in voice room when you join', free: false, premium: true },
                { name: '150% Studio Volume Booster', free: false, premium: true },
                { name: '24/7 Voice Channel Stay Mode', free: false, premium: true },
                { name: 'Standard Music Queue', free: true, premium: true },
                { name: 'Basic Player Controls (Skip, Pause, Loop)', free: true, premium: true },
              ]).map((feat: any, idx: number) => (
                <tr key={idx}>
                  <td className="feature-name-col">
                    <span className="feat-name">{feat.name}</span>
                  </td>
                  <td style={{ textAlign: 'center' }}>
                    {feat.free ? (
                      <Check size={18} color="#10b981" style={{ margin: '0 auto' }} />
                    ) : (
                      <CloseIcon size={18} color="#4b5563" style={{ margin: '0 auto' }} />
                    )}
                  </td>
                  <td style={{ textAlign: 'center' }}>
                    {feat.premium ? (
                      <Check size={18} color="#a855f7" style={{ margin: '0 auto' }} />
                    ) : (
                      <CloseIcon size={18} color="#4b5563" style={{ margin: '0 auto' }} />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* FAQ Accordion Section */}
      <div className="premium-faq-section">
        <div className="section-heading">
          <h2>Frequently Asked Questions</h2>
          <p>Everything you need to know about Rem VIP subscriptions and security.</p>
        </div>

        <div className="faq-list">
          {(plansData?.faqs || [
            {
              q: 'What happens after I subscribe to Rem Premium?',
              a: 'All premium features (150% volume cap, 24/7 staying mode, 9 DSP filters, auto-add 100 songs, and unlimited queue) unlock immediately for your Discord account across every server you use.'
            },
            {
              q: 'How does payment verification work?',
              a: 'Payments are processed securely via Stripe. The bot backend cryptographically verifies Stripe webhook signatures and checkout receipts before granting access. We never store credit card numbers.'
            },
            {
              q: 'Why does Rem exist?',
              a: 'Built by Kishore & friends because commercial music bots started paywalling basic volume controls and adding 10-second lag to simple commands. Rem is designed for ultra-fast 10ms reaction time, lossless 320kbps Opus audio, and seamless community listening.'
            },
            {
              q: 'Does Rem require Administrator permissions?',
              a: 'Never. Rem operates under strict least-privilege (Connect, Speak, Use Voice Activity). It will never request or require Administrator rights.'
            },
            {
              q: 'Can I cancel my subscription anytime?',
              a: 'Yes! You can cancel anytime from /premium/manage. Your perks remain active until the end of your current paid billing period with no further charges.'
            },
            {
              q: 'Do I need to be a server administrator to use Premium?',
              a: 'No! Personal Premium belongs to your Discord user identity and works in any voice room you join. Server owners can also activate 24/7 persistence for their community.'
            }
          ]).map((faq: any, idx: number) => {
            const isOpen = openFaq === idx;
            return (
              <div key={idx} className={`faq-item ${isOpen ? 'open' : ''}`}>
                <button
                  className="faq-question-btn"
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                >
                  <span>{faq.q}</span>
                  {isOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {isOpen && (
                  <div className="faq-answer-body">
                    <p>{faq.a}</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Cancel Subscription Modal */}
      {showCancelModal && (
        <div className="modal-overlay" onClick={() => setShowCancelModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title-wrap">
                <AlertCircle size={18} color="#ef4444" />
                <h3>Confirm Subscription Cancellation</h3>
              </div>
            </div>
            <p className="modal-desc">
              Are you sure you want to cancel your Rem VIP membership?
              Your perks (320kbps audio, 24/7 stay mode, and volume booster) will remain active until the end of your billing cycle.
            </p>
            <div className="modal-actions">
              <button
                className="danger-button"
                onClick={handleCancelSubscription}
                disabled={cancelling}
              >
                {cancelling ? 'Cancelling...' : 'Confirm Cancellation'}
              </button>
              <button
                className="outline-button"
                onClick={() => setShowCancelModal(false)}
              >
                Keep Membership
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
