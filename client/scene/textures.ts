import * as THREE from 'three';
import { mulberry32 } from '../../src';

/** Everything painted in the room is drawn here on canvases, so the 3D view needs no image downloads. */
type Ctx = CanvasRenderingContext2D;
const TAU = Math.PI * 2;

export function paint(w: number, h: number, draw: (ctx: Ctx) => void): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  draw(canvas.getContext('2d')!);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

const RED = '#c8202f';
const PINK = '#ee6f84';
const YELLOW = '#f3b92f';
const BLUE = '#2f58a8';
const GREEN = '#2f7d3a';
const PURPLE = '#7b3f98';

// ---- Kalocsa motifs ---------------------------------------------------------

export function flower(c: Ctx, x: number, y: number, r: number, color = RED, inner = PINK): void {
  c.save();
  c.translate(x, y);
  for (const [n, dist, size, fill] of [
    [8, 0.62, 0.36, color],
    [8, 0.4, 0.24, inner],
  ] as const) {
    c.fillStyle = fill;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU;
      c.beginPath();
      c.arc(Math.cos(a) * r * dist, Math.sin(a) * r * dist, r * size, 0, TAU);
      c.fill();
    }
  }
  c.fillStyle = YELLOW;
  c.beginPath();
  c.arc(0, 0, r * 0.28, 0, TAU);
  c.fill();
  c.fillStyle = '#7a2a12';
  for (let i = 0; i < 6; i++) {
    c.beginPath();
    c.arc(Math.cos(i) * r * 0.15, Math.sin(i) * r * 0.15, r * 0.045, 0, TAU);
    c.fill();
  }
  c.restore();
}

export function tulip(c: Ctx, x: number, y: number, s: number, rot = 0, color = RED): void {
  c.save();
  c.translate(x, y);
  c.rotate(rot);
  c.fillStyle = color;
  c.beginPath();
  c.moveTo(0, s * 0.5);
  c.bezierCurveTo(-s * 0.65, s * 0.4, -s * 0.6, -s * 0.3, -s * 0.42, -s * 0.6);
  c.lineTo(-s * 0.16, -s * 0.22);
  c.lineTo(0, -s * 0.68);
  c.lineTo(s * 0.16, -s * 0.22);
  c.lineTo(s * 0.42, -s * 0.6);
  c.bezierCurveTo(s * 0.6, -s * 0.3, s * 0.65, s * 0.4, 0, s * 0.5);
  c.fill();
  c.fillStyle = YELLOW;
  c.beginPath();
  c.ellipse(0, s * 0.12, s * 0.13, s * 0.24, 0, 0, TAU);
  c.fill();
  c.restore();
}

export function leaf(c: Ctx, x: number, y: number, s: number, rot: number, color = GREEN): void {
  c.save();
  c.translate(x, y);
  c.rotate(rot);
  c.fillStyle = color;
  c.beginPath();
  c.moveTo(0, 0);
  c.quadraticCurveTo(s * 0.5, -s * 0.42, s, 0);
  c.quadraticCurveTo(s * 0.5, s * 0.42, 0, 0);
  c.fill();
  c.strokeStyle = 'rgba(255,255,255,.35)';
  c.lineWidth = s * 0.05;
  c.beginPath();
  c.moveTo(s * 0.1, 0);
  c.lineTo(s * 0.85, 0);
  c.stroke();
  c.restore();
}

/** A posy: one flower with leaves and two tulips, pointing up. */
export function posy(c: Ctx, x: number, y: number, s: number, rot = 0): void {
  c.save();
  c.translate(x, y);
  c.rotate(rot);
  for (const side of [-1, 1]) {
    leaf(c, 0, s * 0.1, s * 0.95, side < 0 ? Math.PI + 0.45 : -0.45);
    leaf(c, 0, s * 0.2, s * 0.8, side < 0 ? Math.PI - 0.25 : 0.25, '#4c9c4a');
    tulip(c, side * s * 0.8, -s * 0.45, s * 0.42, side * 0.6, side < 0 ? BLUE : PURPLE);
    c.fillStyle = YELLOW;
    c.beginPath();
    c.arc(side * s * 1.02, s * 0.08, s * 0.1, 0, TAU);
    c.fill();
  }
  flower(c, 0, 0, s * 0.52);
  tulip(c, 0, -s * 0.82, s * 0.4, 0, RED);
  c.restore();
}

// ---- wood, plaster ------------------------------------------------------------

export function wood(base: string, dark: string, planks: number, seed: number, w = 1024, h = 1024): THREE.CanvasTexture {
  const rng = mulberry32(seed);
  const tex = paint(w, h, (c) => {
    c.fillStyle = base;
    c.fillRect(0, 0, w, h);
    const ph = h / planks;
    for (let p = 0; p < planks; p++) {
      c.globalAlpha = 0.05 + rng() * 0.16;
      c.fillStyle = rng() < 0.5 ? dark : '#fff1d0';
      c.fillRect(0, p * ph, w, ph);
      c.strokeStyle = dark;
      for (let i = 0; i < 26; i++) {
        const y = p * ph + rng() * ph;
        c.globalAlpha = 0.05 + rng() * 0.16;
        c.lineWidth = 0.6 + rng() * 2.2;
        c.beginPath();
        c.moveTo(0, y);
        const wob = (rng() - 0.5) * ph * 0.14;
        c.bezierCurveTo(w * 0.3, y + wob, w * 0.6, y - wob, w, y);
        c.stroke();
      }
      if (planks > 1) {
        c.globalAlpha = 0.6;
        c.lineWidth = 3;
        c.beginPath();
        c.moveTo(0, p * ph);
        c.lineTo(w, p * ph);
        c.stroke();
      }
    }
    c.globalAlpha = 1;
  });
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

/** Whitewashed wall with the blue footing and a painted flower band, as in a tisztaszoba. */
export function wallTexture(): THREE.CanvasTexture {
  const rng = mulberry32(11);
  return paint(2048, 1024, (c) => {
    c.fillStyle = '#e9dfc9';
    c.fillRect(0, 0, 2048, 1024);
    for (let i = 0; i < 900; i++) {
      c.fillStyle = rng() < 0.5 ? 'rgba(255,255,255,.05)' : 'rgba(120,90,50,.035)';
      c.beginPath();
      c.ellipse(rng() * 2048, rng() * 1024, 20 + rng() * 90, 8 + rng() * 36, rng() * 3, 0, TAU);
      c.fill();
    }
    // The wall is 3 m high: 341 px per metre.
    c.fillStyle = '#2c4f8f';
    c.fillRect(0, 1024 - 200, 2048, 200);
    c.fillStyle = RED;
    c.fillRect(0, 1024 - 212, 2048, 8);
    c.fillRect(0, 1024 - 316, 2048, 5);
    for (let x = 64; x < 2048; x += 128) {
      posy(c, x, 1024 - 256, 34);
      c.fillStyle = BLUE;
      c.beginPath();
      c.arc(x + 64, 1024 - 262, 7, 0, TAU);
      c.fill();
    }
  });
}

/** Kékfestő (indigo dyed) cloth with a Kalocsa embroidered border. */
export function clothTexture(): THREE.CanvasTexture {
  const S = 2048;
  return paint(S, S, (c) => {
    const m = S / 2;
    c.fillStyle = '#f2e9d6';
    c.fillRect(0, 0, S, S);
    c.save();
    c.beginPath();
    c.arc(m, m, m * 0.76, 0, TAU);
    c.clip();
    const g = c.createRadialGradient(m, m, 0, m, m, m * 0.76);
    g.addColorStop(0, '#2b4488');
    g.addColorStop(1, '#192a5c');
    c.fillStyle = g;
    c.fillRect(0, 0, S, S);
    // Small white sprigs, the classic print.
    const step = 74;
    for (let row = 0; row * step < S; row++) {
      for (let col = 0; col * step < S; col++) {
        const x = col * step + (row % 2 ? step / 2 : 0);
        const y = row * step;
        c.fillStyle = 'rgba(226,234,255,.42)';
        for (let i = 0; i < 5; i++) {
          c.beginPath();
          c.arc(x + Math.cos((i / 5) * TAU) * 8, y + Math.sin((i / 5) * TAU) * 8, 3.8, 0, TAU);
          c.fill();
        }
        c.fillStyle = 'rgba(226,234,255,.2)';
        c.beginPath();
        c.arc(x + step / 2, y, 3, 0, TAU);
        c.fill();
      }
    }
    c.restore();
    c.strokeStyle = '#f4f0e2';
    c.lineWidth = 7;
    c.setLineDash([3, 17]);
    c.lineCap = 'round';
    for (const r of [0.7, 0.735]) {
      c.beginPath();
      c.arc(m, m, m * r, 0, TAU);
      c.stroke();
    }
    c.setLineDash([]);
    c.strokeStyle = RED;
    c.lineWidth = 12;
    for (const r of [0.775, 0.985]) {
      c.beginPath();
      c.arc(m, m, m * r, 0, TAU);
      c.stroke();
    }
    const n = 22;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU;
      posy(c, m + Math.cos(a) * m * 0.875, m + Math.sin(a) * m * 0.875, 78, a + Math.PI / 2);
      const b = a + TAU / n / 2;
      flower(c, m + Math.cos(b) * m * 0.935, m + Math.sin(b) * m * 0.935, 24, YELLOW, '#f7dc8b');
      flower(c, m + Math.cos(b) * m * 0.81, m + Math.sin(b) * m * 0.81, 18, BLUE, '#8fb0e8');
    }
  });
}

/** The view through the window: sunset over the puszta with a shadoof well. */
export function pusztaTexture(): THREE.CanvasTexture {
  return paint(512, 512, (c) => {
    const g = c.createLinearGradient(0, 0, 0, 512);
    g.addColorStop(0, '#3d4f8f');
    g.addColorStop(0.35, '#d77a6a');
    g.addColorStop(0.62, '#ffc36b');
    g.addColorStop(0.63, '#8a6a2c');
    g.addColorStop(1, '#4c4a1e');
    c.fillStyle = g;
    c.fillRect(0, 0, 512, 512);
    c.fillStyle = '#fff0bd';
    c.beginPath();
    c.arc(350, 288, 34, Math.PI, TAU);
    c.arc(350, 288, 34, 0, Math.PI);
    c.fill();
    c.fillStyle = 'rgba(255,214,170,.5)';
    for (const [x, y, w] of [[120, 130, 90], [330, 90, 120], [230, 190, 70]] as const) {
      c.beginPath();
      c.ellipse(x, y, w, 9, 0, 0, TAU);
      c.fill();
    }
    // Shadoof well (gémeskút) and a far village with a church.
    c.strokeStyle = c.fillStyle = '#2b1a10';
    c.lineWidth = 9;
    c.beginPath();
    c.moveTo(170, 400);
    c.lineTo(170, 250);
    c.stroke();
    c.lineWidth = 6;
    c.beginPath();
    c.moveTo(70, 330);
    c.lineTo(290, 178);
    c.stroke();
    c.lineWidth = 2.5;
    c.beginPath();
    c.moveTo(290, 178);
    c.lineTo(290, 385);
    c.stroke();
    c.fillRect(258, 372, 64, 30);
    c.fillRect(430, 300, 40, 24);
    c.fillRect(462, 280, 12, 44);
    c.beginPath();
    c.moveTo(460, 282);
    c.lineTo(468, 250);
    c.lineTo(476, 282);
    c.fill();
  });
}

export function plateTexture(kind: number): THREE.CanvasTexture {
  return paint(256, 256, (c) => {
    const rim = [BLUE, RED, GREEN][kind % 3]!;
    c.fillStyle = '#f6efdf';
    c.fillRect(0, 0, 256, 256);
    c.strokeStyle = rim;
    c.lineWidth = 9;
    for (const r of [118, 88]) {
      c.beginPath();
      c.arc(128, 128, r, 0, TAU);
      c.stroke();
    }
    for (let i = 0; i < 14; i++) {
      const a = (i / 14) * TAU;
      flower(c, 128 + Math.cos(a) * 103, 128 + Math.sin(a) * 103, 9, i % 2 ? RED : BLUE, YELLOW);
    }
    posy(c, 128, 140, 50);
  });
}

/** Card back in the same embroidery, instead of the blurry scan. */
export function cardBackTexture(): THREE.CanvasTexture {
  return paint(256, 415, (c) => {
    c.fillStyle = '#fbf6e8';
    c.fillRect(0, 0, 256, 415);
    c.fillStyle = '#9c1c28';
    c.fillRect(13, 13, 230, 389);
    c.strokeStyle = '#f4d58a';
    c.lineWidth = 3;
    c.strokeRect(22, 22, 212, 371);
    c.strokeStyle = 'rgba(244,213,138,.26)';
    c.lineWidth = 2;
    c.save();
    c.beginPath();
    c.rect(24, 24, 208, 367);
    c.clip();
    for (let i = -20; i < 40; i++) {
      c.beginPath();
      c.moveTo(i * 22, 0);
      c.lineTo(i * 22 + 415, 415);
      c.moveTo(i * 22, 415);
      c.lineTo(i * 22 + 415, 0);
      c.stroke();
    }
    c.restore();
    for (const flip of [0, Math.PI]) {
      c.save();
      c.translate(128, 207);
      c.rotate(flip);
      tulip(c, 0, -92, 64, 0, '#f6efdf');
      for (const side of [-1, 1]) {
        leaf(c, 0, -44, 70, side < 0 ? Math.PI + 0.6 : -0.6, '#f4d58a');
        flower(c, side * 70, -138, 17, '#f6efdf', '#e9a2a8');
      }
      c.restore();
    }
    flower(c, 128, 207, 42, '#f6efdf', '#e9a2a8');
  });
}

/** Waistcoat over a white shirt. The middle of the canvas is the front of the body. */
export function vestTexture(base: string, trim: string, open: number): THREE.CanvasTexture {
  return paint(1024, 512, (c) => {
    c.fillStyle = base;
    c.fillRect(0, 0, 1024, 512);
    // Shirt in the opening, wider at the neck (top of the canvas).
    c.fillStyle = '#f7f2e6';
    c.beginPath();
    c.moveTo(512 - open, 0);
    c.lineTo(512 + open, 0);
    c.lineTo(512 + open * 0.24, 400);
    c.lineTo(512 - open * 0.24, 400);
    c.fill();
    for (const s of [-1, 1]) {
      c.strokeStyle = trim;
      c.lineWidth = 9;
      c.beginPath();
      c.moveTo(512 + s * open, 0);
      c.lineTo(512 + s * open * 0.24, 400);
      c.lineTo(512 + s * open * 0.24, 512);
      c.stroke();
      for (let i = 0; i < 4; i++) {
        const y = 90 + i * 105;
        const x = 512 + s * (open * (1 - (0.76 * y) / 400) + 58);
        if (i % 2) tulip(c, x, y, 50, s * 0.3, YELLOW);
        else flower(c, x, y, 34);
        leaf(c, x + s * 22, y + 28, 46, s > 0 ? 0.5 : Math.PI - 0.5, '#4c9c4a');
      }
      c.fillStyle = '#e8d9a8';
      for (let i = 0; i < 6; i++) {
        c.beginPath();
        c.arc(512 + s * (open * 0.24 + 14), 250 + i * 44, 8, 0, TAU);
        c.fill();
      }
    }
    for (let x = 40; x < 1024; x += 88) if (Math.abs(x - 512) > open + 130) posy(c, x, 380, 28);
  });
}

export function kerchiefTexture(): THREE.CanvasTexture {
  const tex = paint(512, 512, (c) => {
    c.fillStyle = '#b81f2d';
    c.fillRect(0, 0, 512, 512);
    for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) {
      const cx = x * 128 + (y % 2 ? 64 : 0) + 32;
      leaf(c, cx, y * 128 + 64, 42, 0.6, '#7fbf6a');
      leaf(c, cx, y * 128 + 64, 42, Math.PI - 0.6, '#7fbf6a');
      flower(c, cx, y * 128 + 60, 24, '#f7f2e6', '#f3b92f');
    }
  });
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

/** Linen sleeve with an embroidered band. v = 0 is the wrist. */
export function sleeveTexture(cloth: string, embroidered: boolean): THREE.CanvasTexture {
  return paint(512, 256, (c) => {
    c.fillStyle = cloth;
    c.fillRect(0, 0, 512, 256);
    c.fillStyle = 'rgba(90,80,60,.10)';
    for (let x = 0; x < 512; x += 32) c.fillRect(x, 0, 9, 256);
    if (embroidered) {
      c.fillStyle = RED;
      c.fillRect(0, 244, 512, 7);
      c.fillRect(0, 170, 512, 5);
      for (let x = 32; x < 512; x += 64) flower(c, x, 208, 25, x % 128 ? RED : BLUE, x % 128 ? PINK : '#8fb0e8');
    }
  });
}
