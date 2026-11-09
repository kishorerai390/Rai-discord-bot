import { Component, ErrorInfo, ReactNode, StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Rai Music Uncaught Error:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          minHeight: '100vh',
          background: '#090810',
          color: '#fff',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '24px',
          textAlign: 'center',
          fontFamily: "'Plus Jakarta Sans', sans-serif"
        }}>
          <div style={{
            width: 52,
            height: 52,
            borderRadius: 16,
            background: 'linear-gradient(135deg, #a855f7, #6366f1)',
            display: 'grid',
            placeItems: 'center',
            marginBottom: 16,
            boxShadow: '0 0 25px rgba(168, 85, 247, 0.5)'
          }}>
            <span style={{ fontSize: 24 }}>🎵</span>
          </div>
          <h2 style={{ fontSize: 20, fontWeight: 700, margin: '0 0 8px 0' }}>Rai Music Audio Companion</h2>
          <p style={{ color: '#a49cb8', fontSize: 13, maxWidth: 420, margin: '0 0 16px 0', lineHeight: 1.5 }}>
            A temporary display error occurred. Tap below to reload the real-time music dashboard.
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', justifyContent: 'center', marginBottom: 16 }}>
            <button
              onClick={() => {
                try {
                  if (typeof window !== 'undefined') {
                    window.history.replaceState({}, '', window.location.pathname);
                  }
                } catch {}
                window.location.reload();
              }}
              style={{
                background: 'linear-gradient(135deg, #a855f7, #6366f1)',
                color: '#fff',
                border: 0,
                padding: '10px 22px',
                borderRadius: 10,
                fontWeight: 600,
                cursor: 'pointer',
                fontSize: 14,
                boxShadow: '0 4px 15px rgba(168, 85, 247, 0.4)'
              }}
            >
              Reload Dashboard
            </button>
            <button
              onClick={() => {
                try {
                  localStorage.removeItem('rai_session_token');
                  sessionStorage.clear();
                  window.location.href = '/dashboard';
                } catch {
                  window.location.reload();
                }
              }}
              style={{
                background: 'rgba(255, 255, 255, 0.08)',
                color: '#d4d4d8',
                border: '1px solid rgba(255, 255, 255, 0.15)',
                padding: '10px 18px',
                borderRadius: 10,
                fontWeight: 600,
                cursor: 'pointer',
                fontSize: 14
              }}
            >
              Reset State
            </button>
          </div>
          {this.state.error && (
            <details style={{ marginTop: 10, maxWidth: 500, textAlign: 'left', color: '#f87171', fontSize: 11, background: 'rgba(24, 20, 36, 0.9)', padding: '8px 12px', borderRadius: 8, border: '1px solid rgba(239, 68, 68, 0.2)' }}>
              <summary style={{ cursor: 'pointer', color: '#c084fc', marginBottom: 4 }}>Error Details</summary>
              <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>{this.state.error.message || String(this.state.error)}</pre>
            </details>
          )}
        </div>
      );
    }
    return this.props.children;
  }
}

function mount() {
  let rootEl = document.getElementById('root');
  if (!rootEl) {
    rootEl = document.createElement('div');
    rootEl.id = 'root';
    if (document.body) {
      document.body.appendChild(rootEl);
    } else {
      document.documentElement.appendChild(rootEl);
    }
  }
  createRoot(rootEl).render(
    <StrictMode>
      <ErrorBoundary>
        <App />
      </ErrorBoundary>
    </StrictMode>
  );
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
}
