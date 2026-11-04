// src/pages/EqualizerDSP.tsx
import React from 'react';

/** Placeholder for Equalizer & DSP page */
export default function EqualizerDSP() {
  return (
    <div className="p-4">
      <h2 className="text-xl font-semibold text-purple-400 mb-4 text-center">
        Equalizer & DSP (Coming Soon)
      </h2>
      <div className="space-y-4 max-w-md mx-auto">
        {/* Simple non‑functional sliders */}
        {[...Array(5)].map((_, i) => (
          <div key={i} className="flex items-center">
            <span className="w-12 text-gray-300">Band {i + 1}</span>
            <input
              type="range"
              min="-12"
              max="12"
              defaultValue="0"
              className="flex-1 mx-2"
              disabled
            />
            <span className="w-6 text-gray-400">0dB</span>
          </div>
        ))}
        <p className="text-gray-400 text-center mt-4">
          Real equalizer controls will be added here.
        </p>
      </div>
    </div>
  );
}

