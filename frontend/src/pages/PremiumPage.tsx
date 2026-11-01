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
  ExternalLink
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

      if (plansRes.ok && plansRes.data?.data) {
        setPlansData(plansRes.data.data);
      }
      if (statusRes.ok && statusRes.data?.data) {
        setUserStatus(statusRes.data.data);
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
      {/* Hero Header */}
      <div className="premium-hero">
        <div className="premium-hero-badge">
          <Crown size={14} color="#f59e0b" />
          <span>REMSOUND STUDIO MEMBERSHIP</span>
        </div>
        <h1 className="premium-hero-title">
          Elevate Your Discord Server to <span className="gradient-text">Audiophile Grade</span>
        </h1>
        <p className="premium-hero-desc">
          Enjoy studio-quality 320kbps lossless Opus audio, 24/7 staying mode, AI maid voice DJ announcements, and unrestricted master queue controls.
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
                <span>AI Maid Voice DJ commentary</span>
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
              <span className="plan-name">NyxTune Premium Monthly</span>
              <div className="plan-price">
                <span className="currency">₹</span>
                <span className="price-num">199</span>
                <span className="interval">/ month</span>
              </div>
              <p className="plan-tagline">Maximum fidelity, unlimited queues, and anime voice DJ for active communities.</p>
            </div>

            <div className="plan-features">
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>320kbps Lossless Opus</strong> audio pipeline</span>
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
                <span><strong>AI Anime Voice DJ</strong> (all 5 personalities)</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span><strong>Cross-Platform Playlist Import</strong></span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Zero-downtime session checkpoint recovery</span>
              </div>
            </div>

            <div className="plan-action">
              <button
                className="plan-btn primary"
                disabled={plansData?.payments_enabled === false}
                title={plansData?.payments_enabled === false ? 'Payments currently disabled in showcase mode' : 'Subscribe'}
              >
                {plansData?.payments_enabled === false ? 'Preview Only (Offline)' : 'Upgrade to Monthly'}
              </button>
            </div>
          </div>

          {/* YEARLY PLAN */}
          <div className="plan-card">
            <div className="plan-discount-ribbon">2 MONTHS FREE</div>
            <div className="plan-header">
              <span className="plan-name">NyxTune Premium Yearly</span>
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
                <span>Priority node routing & low-latency voice tier</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Golden VIP member profile badge</span>
              </div>
              <div className="plan-feature-row">
                <Check size={16} color="#a855f7" />
                <span>Personal Discord support channel with developers</span>
              </div>
            </div>

            <div className="plan-action">
              <button
                className="plan-btn primary"
                disabled={plansData?.payments_enabled === false}
                title={plansData?.payments_enabled === false ? 'Payments currently disabled in showcase mode' : 'Subscribe'}
              >
                {plansData?.payments_enabled === false ? 'Preview Only (Offline)' : 'Upgrade Yearly'}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Feature Comparison Matrix */}
      <div className="features-matrix-section">
        <div className="section-heading">
          <h2>Free vs Premium Feature Comparison</h2>
          <p>Every capability verified directly against live bot architecture.</p>
        </div>

        <div className="matrix-table-card">
          <table className="matrix-table">
            <thead>
              <tr>
                <th style={{ width: '56%' }}>Capability / Audio Feature</th>
                <th style={{ width: '22%', textAlign: 'center' }}>Community Free</th>
                <th style={{ width: '22%', textAlign: 'center' }}>Rem Premium VIP</th>
              </tr>
            </thead>
            <tbody>
              {(plansData?.features || []).map((feat: any, idx: number) => (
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
          <p>Everything you need to know about Rem Premium subscriptions and security.</p>
        </div>

        <div className="faq-list">
          {(plansData?.faqs || []).map((faq: any, idx: number) => {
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
              Are you sure you want to cancel your Rem Premium membership?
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

