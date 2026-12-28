import * as THREE from 'three';

/** The back of the cards is drawn here on a canvas. */
type Ctx = CanvasRenderingContext2D;
const TAU = Math.PI * 2;

function paint(w: number, h: number, draw: (ctx: Ctx) => void): THREE.CanvasTexture {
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
const GREEN = '#2f7d3a';

// ---- Kalocsa motifs ---------------------------------------------------------

function flower(c: Ctx, x: number, y: number, r: number, color = RED, inner = PINK): void {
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

function tulip(c: Ctx, x: number, y: number, s: number, rot = 0, color = RED): void {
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

function leaf(c: Ctx, x: number, y: number, s: number, rot: number, color = GREEN): void {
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
