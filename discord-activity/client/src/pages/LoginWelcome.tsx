import React from 'react';

export const LoginWelcome: React.FC = () => {
  return (
    <div className="page-container">
      <h2 className="page-title">Login &amp; Welcome</h2>
      <p className="page-description">Authenticate with Discord to personalize your experience.</p>
      {/* Placeholder – real Discord OAuth flow is handled by the Activity SDK */}
      <div className="placeholder">
        <p>🔑 Click the Discord login button in the header to sign in.</p>
      </div>
    </div>
  );
};

