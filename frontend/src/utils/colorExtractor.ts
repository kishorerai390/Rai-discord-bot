/**
 * Lightweight in-browser Canvas color extractor.
 * Samples an image and computes vibrant primary, secondary, and ambilight glow colors.
 * Zero external dependencies.
 */

export interface ExtractedPalette {
  primary: string;
  secondary: string;
  glow: string;
  border: string;
  isLight: boolean;
}

const DEFAULT_PALETTE: ExtractedPalette = {
  primary: '#a855f7',
  secondary: '#ec4899',
  glow: 'rgba(168, 85, 247, 0.45)',
  border: 'rgba(168, 85, 247, 0.35)',
  isLight: false,
};

const paletteCache = new Map<string, ExtractedPalette>();

export function extractColorsFromImage(imageUrl?: string | null): Promise<ExtractedPalette> {
  if (!imageUrl || imageUrl.includes('placeholder') || imageUrl.includes('default')) {
    return Promise.resolve(DEFAULT_PALETTE);
  }

  if (paletteCache.has(imageUrl)) {
    return Promise.resolve(paletteCache.get(imageUrl)!);
  }

  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';

    const timer = setTimeout(() => {
      resolve(DEFAULT_PALETTE);
    }, 1800);

    img.onload = () => {
      clearTimeout(timer);
      try {
        const canvas = document.createElement('canvas');
        canvas.width = 32;
        canvas.height = 32;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          resolve(DEFAULT_PALETTE);
          return;
        }

        ctx.drawImage(img, 0, 0, 32, 32);
        const imgData = ctx.getImageData(0, 0, 32, 32).data;

        let rSum = 0, gSum = 0, bSum = 0;
        let count = 0;
        let maxSaturation = -1;
        let bestR = 168, bestG = 85, bestB = 247;

        for (let i = 0; i < imgData.length; i += 16) { // sample every 4th pixel
          const r = imgData[i];
          const g = imgData[i + 1];
          const b = imgData[i + 2];
          const a = imgData[i + 3];

          if (a < 128) continue;

          // Skip near-black and near-white
          const max = Math.max(r, g, b);
          const min = Math.min(r, g, b);
          const delta = max - min;
          const brightness = (max + min) / 2;

          if (brightness < 20 || brightness > 240) continue;

          const sat = delta / (max || 1);
          if (sat > maxSaturation) {
            maxSaturation = sat;
            bestR = r;
            bestG = g;
            bestB = b;
          }

          rSum += r;
          gSum += g;
          bSum += b;
          count++;
        }

        if (count === 0 || maxSaturation < 0.15) {
          // If monochromatic or sampling returned nothing, default to vibrant violet
          bestR = 168;
          bestG = 85;
          bestB = 247;
        }

        // Secondary color: shift hue slightly or complement
        const secR = Math.min(255, Math.max(0, Math.round(bestR * 0.7 + bestB * 0.4)));
        const secG = Math.min(255, Math.max(0, Math.round(bestG * 0.8 + 20)));
        const secB = Math.min(255, Math.max(0, Math.round(bestB * 0.9 + bestR * 0.3)));

        const primaryHex = `#${((1 << 24) + (bestR << 16) + (bestG << 8) + bestB).toString(16).slice(1)}`;
        const secondaryHex = `#${((1 << 24) + (secR << 16) + (secG << 8) + secB).toString(16).slice(1)}`;
        const glowRgba = `rgba(${bestR}, ${bestG}, ${bestB}, 0.5)`;
        const borderRgba = `rgba(${bestR}, ${bestG}, ${bestB}, 0.35)`;

        const result: ExtractedPalette = {
          primary: primaryHex,
          secondary: secondaryHex,
          glow: glowRgba,
          border: borderRgba,
          isLight: (bestR * 0.299 + bestG * 0.587 + bestB * 0.114) > 160,
        };

        paletteCache.set(imageUrl, result);
        resolve(result);
      } catch {
        resolve(DEFAULT_PALETTE);
      }
    };

    img.onerror = () => {
      clearTimeout(timer);
      resolve(DEFAULT_PALETTE);
    };

    img.src = imageUrl;
  });
}

