import * as THREE from 'three';
import { cardId, currentWinner, type Card, type Play, type Suit } from '../../src';
import { light } from './assets';
import { CardKit, pose, RATIO, type CardObj, type Pose } from './cards';
import { ownHand, Person } from './people';
import { Room, RX, RZ, TABLE_Y } from './room';

export interface SceneState {
  handNumber: number;
  me: number;
  /** My cards in the order I arranged them. */
  cards: Card[];
  playable: Set<string>;
  canPlay: boolean;
  busy: boolean;
  /** The others, in the order they sit after me (left to right). */
  opponents: { seat: number; cards: number }[];
  turn: number | null;
  trick: Play[];
  lastTrick: Play[];
  /** Tricks won per table seat. */
  tricks: number[];
  trump: Suit | null;
}

export interface SceneEvents {
  /** A playable card landed on the table. False: it was not played (a question came up), so it comes back. */
  onPlay: (card: Card) => boolean;
  onReject: () => void;
  onReorder: (ids: string[]) => void;
  /** False while cards are still flying to the table or to somebody's pile. */
  onSettled: (settled: boolean) => void;
  /** Who takes the trick that is being shown, or null. */
  onWinner: (seat: number | null) => void;
}

const TW = 0.29; // width of a card on the table
const TRICK_Z = -0.24;
const FLAT = -Math.PI / 2;
const GOLD = '#d9a13a';
const DECK = new THREE.Vector3(0.6, TABLE_Y + 0.05, -0.08);

interface Drag {
  card: CardObj;
  pointerId: number;
  startX: number;
  startY: number;
  x: number;
  y: number;
  /** Where on the card it was grabbed, in hand-plane units. */
  gx: number;
  gy: number;
  vx: number;
  vy: number;
  at: number;
  moved: boolean;
}

interface Seat {
  person: Person;
  cards: CardObj[];
  dir: THREE.Vector2;
}

export class TableScene {
  private renderer: THREE.WebGLRenderer;
  private world = new THREE.Scene();
  /** My own hand is drawn in a second pass, so it can never sink into the table. */
  private near = new THREE.Scene();
  private handRoot = new THREE.Group();
  private camera = new THREE.PerspectiveCamera(60, 1, 0.05, 30);
  private kit = new CardKit();
  private room = new Room();
  private seats = new Map<number, Seat>();
  private hand: CardObj[] = [];
  private table = new Map<string, CardObj>();
  private leaving = new Set<CardObj>();
  private piles = new Map<number, THREE.Group>();
  private pileCount: number[] = [];
  private deck = new THREE.Group();
  private emblem: THREE.Mesh;
  private emblems = new Map<Suit, THREE.Texture>();
  private fist = new THREE.Group();
  private pinch = new THREE.Group();
  /** The arm that carries a card reaches past my other cards, so it is drawn before them ... */
  private reach = new THREE.Scene();
  private arm = new THREE.Group();
  /** An upright phone looks down more steeply, away from the lamp: its cards need some light of their own. */
  private fill = new THREE.DirectionalLight('#ffe9cf', 0);
  /** ... and only the fingers, above this plane, are drawn again on top of the card. */
  private wrist = new THREE.Plane();
  private gone = false;
  private state: SceneState | null = null;
  private scheduled = new Set<string>();
  private queued = new Map<number, number>();
  private seenTricks = 0;
  private queue: { run: () => void; wait: number }[] = [];
  private wait = 0;
  private settled = true;
  private drag: Drag | null = null;
  /** A card I dropped that the server has not confirmed yet. */
  private sent: CardObj | null = null;
  private hover = '';
  private pointer = new THREE.Vector2(0, 0);
  private sway = new THREE.Vector2(0, 0);
  private hh = 0.5;
  private layout = { cw: 0.2, step: 0.1, y: -0.4, top: -0.2 };
  private eye = new THREE.Vector3();
  private aim = new THREE.Vector3();
  private raf = 0;
  private last = 0;
  private lastDraw = 0;
  private slow = 0;
  private pictures = 0;
  private ratio = Math.min(window.devicePixelRatio || 1, 1.75);
  private still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  private observer: ResizeObserver;
  private stopDrag: () => void = () => {};
  private labels = new Map<number, HTMLElement>();
  private env: THREE.WebGLRenderTarget | null = null;

  constructor(
    private box: HTMLElement,
    private events: SceneEvents,
  ) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    const r = this.renderer;
    r.autoClear = false;
    r.shadowMap.enabled = true;
    r.shadowMap.autoUpdate = false; // the dearest part of a picture, see frame()
    r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMapping = THREE.AgXToneMapping; // the painted light of the room went through the same curve
    r.domElement.className = 'scene-canvas';
    box.appendChild(r.domElement);

    this.world.background = new THREE.Color('#140c07');

    // The one lamp over the table that throws shadows. Everything else that lights the room is in
    // env.hdr; strength and colour are those of the lamp in art/room.py.
    const lamp = (shadow: boolean) => {
      const l = new THREE.SpotLight(new THREE.Color().setRGB(1, 0.8, 0.56), 22.9, 0, 1.25, 0.6, 2);
      l.position.set(0.15, 2.3, 0.35);
      l.target.position.set(0, 0.8, -0.25);
      l.castShadow = shadow;
      return l;
    };
    const main = lamp(true);
    const small = Math.min(innerWidth, innerHeight) < 600;
    main.shadow.mapSize.setScalar(small ? 1024 : 2048);
    main.shadow.camera.near = 0.3;
    main.shadow.camera.far = 4;
    main.shadow.bias = -0.0004;
    main.shadow.normalBias = 0.008;
    main.shadow.radius = 5;
    this.world.add(this.room.group, main, main.target, this.deck);
    const mine = lamp(false);
    this.fill.position.set(0.2, 1.6, 1.2);
    this.near.add(this.handRoot, mine, mine.target, this.fill);
    const armLamp = lamp(false);
    this.reach.add(this.arm, armLamp, armLamp.target);
    this.near.environmentIntensity = this.reach.environmentIntensity = 1.25; // my cards have the lamp behind them
    r.localClippingEnabled = true;
    void this.load();

    this.emblem = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.36, depthWrite: false }));
    this.emblem.rotation.x = FLAT;
    this.emblem.position.set(0, TABLE_Y + 0.003, TRICK_Z);
    this.emblem.visible = false;
    this.world.add(this.emblem);

    this.pinch.visible = false;
    this.near.add(this.pinch);
    this.handRoot.add(this.fist);

    r.domElement.addEventListener('pointerdown', this.down);
    window.addEventListener('pointermove', this.hoverMove);
    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(box);
    this.resize();
    this.raf = requestAnimationFrame(this.frame);
  }

  /** The room, the light and my hand arrive a moment later; the cards can be played before that. */
  private async load(): Promise<void> {
    try {
      const jobs = [
        light().then((hdr) => {
          if (this.gone) return;
          hdr.mapping = THREE.EquirectangularReflectionMapping;
          const pmrem = new THREE.PMREMGenerator(this.renderer);
          this.env = pmrem.fromEquirectangular(hdr);
          pmrem.dispose();
          this.world.environment = this.near.environment = this.reach.environment = this.env.texture;
        }),
        this.room.load(),
        ownHand().then((h) => {
          this.fist.add(h);
          this.arm.add(h.clone());
          const fingers = h.clone();
          fingers.traverse((o) => {
            const m = o as THREE.Mesh;
            if (!m.isMesh) return;
            const mat = (m.material as THREE.Material).clone();
            mat.clippingPlanes = [this.wrist];
            m.material = mat;
          });
          this.pinch.add(fingers);
        }),
      ];
      await Promise.all(jobs);
    } catch (err) {
      console.error(err);
    }
  }

  dispose(): void {
    this.gone = true;
    this.room.dispose();
    cancelAnimationFrame(this.raf);
    this.stopDrag();
    this.observer.disconnect();
    window.removeEventListener('pointermove', this.hoverMove);
    this.renderer.domElement.remove();
    this.reset();
    for (const scene of [this.world, this.reach, this.near]) {
      scene.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        for (const x of Array.isArray(m.material) ? m.material : m.material ? [m.material] : []) {
          (x as THREE.MeshStandardMaterial).map?.dispose();
          x.dispose();
        }
      });
    }
    this.emblems.forEach((t) => t.dispose());
    this.kit.dispose();
    this.env?.dispose();
    this.renderer.dispose();
  }

  /** The name tag of a player; the scene keeps it above their head. */
  setLabel(seat: number, el: HTMLElement | null): void {
    if (el) this.labels.set(seat, el);
    else this.labels.delete(seat);
  }

  // ---------------------------------------------------------------------------
  // Following the game
  // ---------------------------------------------------------------------------

  update(s: SceneState): void {
    const prev = this.state;
    this.state = s;
    const total = s.tricks.reduce((a, b) => a + b, 0);
    const fresh = !prev || prev.handNumber !== s.handNumber || total < this.seenTricks;
    if (fresh) {
      this.reset();
      this.pileCount = [...s.tricks];
      this.seenTricks = total;
    }
    if (fresh || prev!.opponents.map((o) => o.seat).join() !== s.opponents.map((o) => o.seat).join()) this.seatPeople();
    if (!prev || prev.trump !== s.trump) this.showTrump(s.trump);

    // The old trick is finished first, then the new cards come down one by one.
    if (total > this.seenTricks) {
      this.seenTricks = total;
      const cards = s.lastTrick;
      const ids = new Set(cards.map((p) => cardId(p.card)));
      this.push(() => {
        for (const [id, c] of this.table) if (!ids.has(id)) this.toPile(c, s.me);
      }, 0);
      cards.forEach((p) => this.schedule(p));
      if (cards.length > 0) {
        const winner = currentWinner(cards, s.trump);
        this.push(() => {}, 0.35);
        this.push(() => {
          this.table.get(cardId(winner.card))?.tint(false, GOLD);
          this.events.onWinner(winner.seat);
        }, 1.15);
        this.push(() => {
          this.events.onWinner(null);
          for (const c of [...this.table.values()]) this.toPile(c, winner.seat);
          this.pileCount = [...s.tricks];
        }, 0.3);
      }
    }
    for (const p of s.trick) {
      if (fresh) this.scheduled.add(cardId(p.card));
      if (fresh) this.lay(p, true);
      else this.schedule(p);
    }

    this.syncHand();
    this.syncFans();
    if (fresh) this.drawPiles();
    this.syncDeck();
    if (this.queue.length > 0) this.setSettled(false);
  }

  private reset(): void {
    this.endDrag();
    for (const c of [...this.hand, ...this.table.values(), ...this.leaving]) c.dispose();
    this.hand = [];
    this.table.clear();
    this.leaving.clear();
    this.scheduled.clear();
    this.queued.clear();
    this.queue = [];
    this.wait = 0;
    this.sent = null;
    for (const p of this.piles.values()) p.removeFromParent();
    this.piles.clear();
    this.events.onWinner(null);
    this.setSettled(true);
  }

  private push(run: () => void, wait: number): void {
    this.queue.push({ run, wait });
  }

  private setSettled(v: boolean): void {
    if (v === this.settled) return;
    this.settled = v;
    this.events.onSettled(v);
  }

  private schedule(p: Play): void {
    const id = cardId(p.card);
    if (this.scheduled.has(id)) return;
    this.scheduled.add(id);
    if (p.seat !== this.state!.me) this.queued.set(p.seat, (this.queued.get(p.seat) ?? 0) + 1);
    this.push(() => this.lay(p, false), 0.48);
  }

  /** Runs everything that is still waiting, for a player who does not want to wait. */
  private flush(): void {
    while (this.queue.length > 0) this.queue.shift()!.run();
    this.wait = 0;
  }

  private slot(seat: number, id: string): Pose {
    const dir = this.seats.get(seat)?.dir ?? new THREE.Vector2(0, 1);
    // A little untidy, but always the same for the same card.
    let n = 0;
    for (const ch of id) n = (n * 31 + ch.charCodeAt(0)) % 997;
    const turn = ((n % 100) / 100 - 0.5) * 0.22;
    return pose(
      new THREE.Vector3(dir.x * 0.44, TABLE_Y + 0.006 + this.table.size * 0.0028, TRICK_Z + dir.y * (dir.y < 0 ? 0.25 : 0.2)),
      new THREE.Euler(FLAT, 0, turn - dir.x * 0.12, 'YXZ'),
      TW,
    );
  }

  private lay(p: Play, instant: boolean): void {
    const id = cardId(p.card);
    if (this.table.has(id)) return;
    const me = this.state!.me;
    let obj = p.seat === me ? this.hand.find((c) => c.id === id) : undefined;
    if (obj) this.hand.splice(this.hand.indexOf(obj), 1);
    else obj = this.kit.make(p.card);
    const to = this.slot(p.seat, id);
    this.table.set(id, obj);
    obj.tint(false, null);
    if (instant) {
      this.world.add(obj.group);
      obj.set(to);
      obj.target = to;
      return;
    }
    const seat = this.seats.get(p.seat);
    if (seat) {
      const left = (this.queued.get(p.seat) ?? 1) - 1;
      this.queued.set(p.seat, left);
      // It leaves the player's hand with its back to us and turns over on the way.
      const at = new THREE.Vector3();
      seat.person.fan.getWorldPosition(at);
      const q = seat.person.fan.getWorldQuaternion(new THREE.Quaternion());
      this.world.add(obj.group);
      obj.set({ p: at, q, s: 0.105 });
      seat.person.throwCard();
      this.syncFans();
      obj.fly(to, 0.55, { arc: 0.2, spin: 0.9 });
    } else {
      this.world.attach(obj.group);
      obj.fly(to, 0.42, { arc: 0.1, spin: -0.7 });
    }
  }

  private pileSpot(seat: number): THREE.Vector3 {
    const s = this.seats.get(seat);
    if (!s) return new THREE.Vector3(0.72, TABLE_Y, 0.12);
    const side = s.dir.x < -0.2 ? -1 : 1; // on the outside, away from the trick
    return new THREE.Vector3(s.dir.x * 0.8 + side * 0.24 * Math.abs(s.dir.y), TABLE_Y, s.dir.y * 0.66 + 0.02);
  }

  private toPile(c: CardObj, seat: number): void {
    this.table.delete(c.id);
    this.leaving.add(c);
    c.tint(false, null);
    const p = this.pileSpot(seat);
    p.y += 0.02 + (this.pileCount[seat] ?? 0) * 0.012;
    c.fly(pose(p, new THREE.Euler(-FLAT, 0, 0.3), 0.12), 0.45, {
      arc: 0.06,
      done: () => {
        this.leaving.delete(c);
        c.dispose();
        this.drawPiles();
      },
    });
  }

  /** The tricks each player has won lie crosswise in front of them, so everybody can count them. */
  private drawPiles(): void {
    this.pileCount.forEach((count, seat) => {
      let g = this.piles.get(seat);
      if (!g) {
        g = new THREE.Group();
        this.piles.set(seat, g);
        this.world.add(g);
      }
      g.position.copy(this.pileSpot(seat));
      for (let i = g.children.length; i < count; i++) {
        const c = this.kit.make(null).group;
        c.scale.set(0.12, 0.12, 0.12 * 5);
        c.position.y = 0.005 + i * 0.0095;
        c.rotation.set(FLAT, 0, i % 2 ? 1.35 : 0.1, 'YXZ');
        g.add(c);
      }
    });
  }

  private syncDeck(): void {
    const s = this.state!;
    const inPlay = s.cards.length + s.opponents.reduce((n, o) => n + o.cards, 0) + s.trick.length + s.tricks.reduce((a, b) => a + b, 0) * (s.opponents.length + 1);
    const left = Math.max(0, 24 - inPlay);
    while (this.deck.children.length > left) this.deck.children.at(-1)!.removeFromParent();
    for (let i = this.deck.children.length; i < left; i++) {
      const c = this.kit.make(null).group;
      c.scale.setScalar(0.13);
      c.rotation.set(FLAT, 0, 0.35 + Math.sin(i * 5) * 0.05, 'YXZ');
      c.position.set(DECK.x, TABLE_Y + 0.003 + i * 0.0021, DECK.z);
      this.deck.add(c);
    }
  }

  private showTrump(trump: Suit | null): void {
    this.emblem.visible = trump !== null;
    if (!trump) return;
    const file = { tok: 'bell', zold: 'leaf', piros: 'heart', makk: 'acorn' }[trump];
    const mat = this.emblem.material as THREE.MeshBasicMaterial;
    const fit = (t: THREE.Texture) => {
      const img = t.image as HTMLImageElement | undefined;
      if (img?.width) this.emblem.scale.set((0.4 * img.width) / img.height, 0.4, 1);
    };
    let tex = this.emblems.get(trump);
    if (!tex) {
      tex = new THREE.TextureLoader().load(`/cards/suit-${file}.png`, fit);
      tex.colorSpace = THREE.SRGBColorSpace;
      this.emblems.set(trump, tex);
    } else fit(tex);
    mat.map = tex;
    mat.needsUpdate = true;
  }

  // ---------------------------------------------------------------------------
  // People
  // ---------------------------------------------------------------------------

  private seatPeople(): void {
    for (const s of this.seats.values()) {
      s.cards.forEach((c) => c.dispose());
      s.person.group.removeFromParent();
    }
    const old = this.seats;
    this.seats = new Map();
    const list = this.state!.opponents;
    const portrait = this.camera.aspect < 0.9;
    const spread = list.length === 1 ? [0] : list.length === 2 ? (portrait ? [-22, 22] : [-30, 30]) : portrait ? [-36, 0, 36] : [-43, 0, 43];
    list.forEach((o, i) => {
      const a = THREE.MathUtils.degToRad(spread[i]!);
      const dir = new THREE.Vector2(Math.sin(a), -Math.cos(a));
      const person = old.get(o.seat)?.person ?? new Person(o.seat);
      person.group.position.set(dir.x * (RX + 0.27), 0.03, dir.y * (RZ + 0.27));
      person.group.rotation.y = Math.atan2(-person.group.position.x, TRICK_Z - person.group.position.z);
      this.world.add(person.group);
      this.seats.set(o.seat, { person, cards: [], dir });
    });
    // The bottle and the bowl stand in the gaps between the people.
    const spots = [[-0.62, -0.46, 0.62, -0.44], [-0.09, -0.76, 0.17, -0.74], [-0.38, -0.74, 0.4, -0.72]][Math.min(list.length, 3) - 1] ?? [-0.62, -0.46, 0.62, -0.44];
    this.room.place(spots[0]!, spots[1]!, spots[2]!, spots[3]!);
    this.piles.forEach((g) => g.removeFromParent());
    this.piles.clear();
    if (this.pileCount.length > 0) this.drawPiles();
  }

  private syncFans(): void {
    for (const o of this.state!.opponents) {
      const seat = this.seats.get(o.seat);
      if (!seat) continue;
      const n = o.cards + (this.queued.get(o.seat) ?? 0);
      while (seat.cards.length > n) seat.cards.pop()!.dispose();
      while (seat.cards.length < n) {
        const c = this.kit.make(null);
        c.set(pose(new THREE.Vector3(0, -0.1, 0), new THREE.Euler(), 0.02));
        seat.person.fan.add(c.group);
        seat.cards.push(c);
      }
      seat.cards.forEach((c, i) => {
        const t = i - (n - 1) / 2;
        const a = -t * 0.13;
        // The fan opens around a point below the cards.
        c.target = pose(new THREE.Vector3(-Math.sin(a) * 0.17, Math.cos(a) * 0.17 - 0.15, i * 0.0022), new THREE.Euler(0, 0, a), 0.105);
      });
    }
  }

  // ---------------------------------------------------------------------------
  // My hand
  // ---------------------------------------------------------------------------

  private syncHand(): void {
    const s = this.state!;
    const wanted = new Map(s.cards.map((c) => [cardId(c), c]));
    // Cards that left the hand: normally `lay` already took them, or is about to.
    for (const c of [...this.hand]) {
      if (wanted.has(c.id)) continue;
      if (this.drag?.card === c) this.endDrag();
      if (this.sent === c) this.sent = null;
      if (this.scheduled.has(c.id)) continue;
      this.hand.splice(this.hand.indexOf(c), 1);
      c.dispose();
    }
    if (this.sent && !s.busy) {
      // The server said no: the card comes back.
      this.table.delete(this.sent.id);
      this.scheduled.delete(this.sent.id);
      this.handRoot.attach(this.sent.group);
      this.hand.push(this.sent);
      this.sent = null;
    }
    const flat = new THREE.Quaternion().setFromEuler(new THREE.Euler(-FLAT, 0, 0));
    let fresh = 0;
    this.handRoot.updateMatrixWorld(true);
    for (const [id, card] of wanted) {
      if (this.hand.some((c) => c.id === id) || this.sent?.id === id || this.table.has(id)) continue;
      const obj = this.kit.make(card);
      this.near.add(obj.group);
      obj.set({ p: DECK, q: flat, s: 0.13 });
      this.handRoot.attach(obj.group);
      this.hand.push(obj);
      obj.fly({ p: obj.group.position.clone(), q: obj.group.quaternion.clone(), s: obj.group.scale.x }, 0.5, { arc: 0.08, delay: 0.09 * fresh++ });
    }
    const order = new Map(s.cards.map((c, i) => [cardId(c), i]));
    this.hand.sort((a, b) => (order.get(a.id) ?? 99) - (order.get(b.id) ?? 99));
    this.layHand();
  }

  private layHand(): void {
    const s = this.state;
    if (!s) return;
    const n = this.hand.length;
    const { cw, step, y } = this.layout;
    this.hand.forEach((c, i) => {
      const can = s.canPlay && s.playable.has(c.id);
      if (this.drag?.card === c && this.drag.moved) return;
      const t = i - (n - 1) / 2;
      const up = (can ? 0.045 : 0) + (this.hover === c.id ? 0.07 : 0);
      const rot = -t * 0.042;
      const drop = t * t * step * 0.045;
      const target = pose(
        new THREE.Vector3(t * step - Math.sin(rot) * up, y - drop + up * this.hh * 1.6, -1 + i * 0.0055),
        new THREE.Euler(-0.06, 0, rot),
        cw,
      );
      c.target = target;
      c.tint(s.canPlay && !can, can ? GOLD : null, true);
    });
    this.fist.visible = n > 0;
    this.fist.position.set(-cw * 0.1, -this.hh + cw * 0.12, -1 + (n / 2) * 0.0055);
    this.fist.scale.setScalar(cw / 0.095);
  }

  /** Pointer position on the plane one unit in front of the eye. */
  private plane(x: number, y: number): THREE.Vector2 {
    const r = this.box.getBoundingClientRect();
    return new THREE.Vector2((((x - r.left) / r.width) * 2 - 1) * this.hh * this.camera.aspect, (1 - ((y - r.top) / r.height) * 2) * this.hh);
  }

  private cardAt(p: THREE.Vector2): CardObj | null {
    for (let i = this.hand.length - 1; i >= 0; i--) {
      const c = this.hand[i]!;
      const t = c.target;
      if (!t || c.flying) continue;
      const a = -2 * Math.atan2(t.q.z, t.q.w);
      const dx = p.x - t.p.x;
      const dy = p.y - t.p.y;
      const x = dx * Math.cos(a) - dy * Math.sin(a);
      const y = dx * Math.sin(a) + dy * Math.cos(a);
      // The strip under a raised card still belongs to it, otherwise it would flicker.
      if (Math.abs(x) <= t.s / 2 && y <= (t.s * RATIO) / 2 && y >= (-t.s * RATIO) / 2 - 0.12) return c;
    }
    return null;
  }

  private hoverMove = (e: PointerEvent) => {
    const r = this.box.getBoundingClientRect();
    this.pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2);
    if (this.drag || e.pointerType !== 'mouse') return;
    const c = e.target === this.renderer.domElement ? this.cardAt(this.plane(e.clientX, e.clientY)) : null;
    const id = c?.id ?? '';
    this.renderer.domElement.style.cursor = c ? 'grab' : '';
    if (id !== this.hover) {
      this.hover = id;
      this.layHand();
    }
  };

  // The listeners of a drag sit on the window, so a release is never missed (see Hand.tsx).
  private down = (e: PointerEvent) => {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (this.drag) this.endDrag();
    const p = this.plane(e.clientX, e.clientY);
    const card = this.cardAt(p);
    if (!card || !card.target) return;
    e.preventDefault();
    this.drag = {
      card,
      pointerId: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      x: e.clientX,
      y: e.clientY,
      gx: p.x - card.target.p.x,
      gy: p.y - card.target.p.y,
      vx: 0,
      vy: 0,
      at: performance.now(),
      moved: false,
    };
    const move = (ev: PointerEvent) => this.moveDrag(ev);
    const up = (ev: PointerEvent) => this.dropCard(ev);
    const cancel = (ev: PointerEvent) => {
      if (ev.pointerId === this.drag?.pointerId) this.endDrag();
    };
    const blur = () => this.endDrag();
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', cancel);
    window.addEventListener('blur', blur);
    this.stopDrag = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', cancel);
      window.removeEventListener('blur', blur);
      this.stopDrag = () => {};
    };
  };

  private moveDrag(e: PointerEvent): void {
    const d = this.drag;
    if (!d || e.pointerId !== d.pointerId) return;
    if (e.pointerType === 'mouse' && (e.buttons & 1) === 0) {
      this.endDrag();
      return;
    }
    if (!d.moved) {
      if (Math.hypot(e.clientX - d.startX, e.clientY - d.startY) < 6) return;
      d.moved = true;
      this.near.attach(d.card.group);
      this.renderer.domElement.style.cursor = 'grabbing';
      this.layHand();
    }
    const now = performance.now();
    const dt = Math.max(1, now - d.at);
    const k = Math.min(1, dt / 40);
    d.vx += ((e.clientX - d.x) / dt - d.vx) * k;
    d.vy += ((e.clientY - d.y) / dt - d.vy) * k;
    d.x = e.clientX;
    d.y = e.clientY;
    d.at = now;

    const p = this.plane(d.x, d.y);
    if (p.y < this.layout.top) {
      const others = this.hand.filter((c) => c !== d.card);
      const n = others.length;
      const index = others.filter((_, i) => (i - (n - 1) / 2) * this.layout.step < p.x - d.gx).length;
      if (this.hand.indexOf(d.card) !== index) {
        this.hand = [...others.slice(0, index), d.card, ...others.slice(index)];
        this.layHand();
        this.events.onReorder(this.hand.map((c) => c.id));
      }
    }
  }

  private dropCard(e: PointerEvent): void {
    const d = this.drag;
    if (!d || e.pointerId !== d.pointerId) return;
    const s = this.state!;
    // Over the table, or flicked upwards.
    const flick = performance.now() - d.at < 90 && d.vy < -0.7;
    const out = d.moved && (this.plane(e.clientX, e.clientY).y > this.layout.top || flick);
    const card = d.card;
    this.endDrag();
    if (!out || !card.card) return;
    if (!s.canPlay || !s.playable.has(card.id)) {
      this.events.onReject();
      return;
    }
    if (!this.events.onPlay(card.card)) return;
    this.flush();
    this.scheduled.add(card.id);
    this.hand.splice(this.hand.indexOf(card), 1);
    this.world.attach(card.group);
    card.tint(false, null);
    const to = this.slot(s.me, card.id);
    this.table.set(card.id, card);
    this.sent = card;
    card.fly(to, 0.34, { arc: 0.07, spin: THREE.MathUtils.clamp(d.vx * 0.8, -1.4, 1.4) });
    this.layHand();
  }

  private endDrag(): void {
    this.stopDrag();
    const d = this.drag;
    this.drag = null;
    this.pinch.visible = false;
    this.renderer.domElement.style.cursor = '';
    if (!d) return;
    this.hover = '';
    if (d.moved) this.handRoot.attach(d.card.group);
    this.layHand();
  }

  /** Where the dragged card should be right now, in world space. */
  private dragPose(d: Drag): Pose {
    const p = this.plane(d.x, d.y);
    const over = THREE.MathUtils.smoothstep(p.y, this.layout.top - 0.04, this.layout.top + 0.16);
    const near = new THREE.Vector3(p.x - d.gx, p.y - d.gy, -0.93).applyMatrix4(this.handRoot.matrixWorld);
    const tilt = new THREE.Euler(THREE.MathUtils.clamp(d.vy * 0.25, -0.4, 0.4), 0, THREE.MathUtils.clamp(-d.vx * 0.22, -0.35, 0.35));
    const q = this.handRoot.quaternion.clone().multiply(new THREE.Quaternion().setFromEuler(tilt));
    const s = this.layout.cw * 1.04;
    if (over === 0) return { p: near, q, s };
    // Above the table: on the line of sight, a hand's breadth over the cloth.
    const ray = new THREE.Vector3(p.x, p.y, -1).applyMatrix4(this.handRoot.matrixWorld).sub(this.camera.position).normalize();
    const far = this.camera.position.clone().addScaledVector(ray, Math.min(2.6, (TABLE_Y + 0.17 - this.camera.position.y) / Math.min(-0.2, ray.y)));
    const lying = new THREE.Quaternion().setFromEuler(new THREE.Euler(FLAT + 0.45, 0, tilt.z));
    return { p: near.lerp(far, over), q: q.slerp(lying, over), s: s + (TW * 1.05 - s) * over };
  }

  // ---------------------------------------------------------------------------
  // Drawing
  // ---------------------------------------------------------------------------

  private resize(): void {
    const w = Math.max(1, this.box.clientWidth);
    const h = Math.max(1, this.box.clientHeight);
    const cam = this.camera;
    const wasPortrait = cam.aspect < 0.9;
    cam.aspect = w / h;
    const portrait = cam.aspect < 0.9;
    // A narrow window looks from further back and higher, so everybody still fits.
    cam.fov = portrait ? 66 : 60;
    this.fill.intensity = portrait ? 1.3 : 0;
    this.eye.set(0, portrait ? 2.05 : 1.85, portrait ? 1.6 : 1.3);
    this.aim.set(0, portrait ? 0.76 : 0.97, portrait ? -0.3 : -0.42);
    cam.updateProjectionMatrix();
    this.renderer.setPixelRatio(this.ratio);
    this.renderer.setSize(w, h);

    this.hh = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
    const half = this.hh * cam.aspect;
    const n = 8;
    // On a wide window the side panels keep the edges, so the fan stays in the middle.
    const room = Math.min(half * 2 * (portrait ? 0.95 : 0.62), this.hh * 2.3);
    let cw = this.hh * 0.37;
    let step = cw * 0.68;
    if (cw + step * (n - 1) > room) {
      step = (room - cw) / (n - 1);
      if (step < cw * 0.42) {
        cw = room / (1 + 0.42 * (n - 1));
        step = cw * 0.42;
      }
    }
    const y = -this.hh + (cw * RATIO) / 2 - cw * (portrait ? -0.05 : 0.44);
    this.layout = { cw, step, y, top: y + (cw * RATIO) / 2 + 0.06 };
    if (this.state && wasPortrait !== portrait) {
      this.seatPeople();
      this.syncFans();
    }
    this.layHand();
    this.lastDraw = 0;
  }

  private frame = (now: number) => {
    this.raf = requestAnimationFrame(this.frame);
    const dt = THREE.MathUtils.clamp((now - this.last) / 1000, 0, 0.2);
    // At rest thirty pictures a second are plenty and spare the battery.
    const lively = this.drag !== null || this.queue.length > 0 || !this.settled || this.hand.some((c) => c.flying) || this.hover !== '';
    if (!lively && now - this.lastDraw < 30) return;
    this.last = now;
    this.pace(now - this.lastDraw, lively);
    this.lastDraw = now;
    const t = now / 1000;

    // ---- the story
    this.wait -= dt;
    while (this.wait <= 0 && this.queue.length > 0) {
      const e = this.queue.shift()!;
      e.run();
      this.wait = e.wait;
    }
    if (this.queue.length === 0 && this.wait <= 0 && !this.sent) this.setSettled(true);

    // ---- the eye follows the pointer a little
    const calm = this.still || this.drag ? 0 : 1;
    this.sway.x += (this.pointer.x * 0.055 * calm - this.sway.x) * 0.05;
    this.sway.y += (this.pointer.y * 0.03 * calm - this.sway.y) * 0.05;
    const cam = this.camera;
    cam.position.set(this.eye.x + this.sway.x, this.eye.y + this.sway.y, this.eye.z);
    cam.lookAt(this.aim.x + this.sway.x * 1.6, this.aim.y + this.sway.y, this.aim.z);
    cam.updateMatrixWorld(true);
    this.handRoot.position.copy(cam.position);
    this.handRoot.quaternion.copy(cam.quaternion);
    this.handRoot.updateMatrixWorld(true);

    // ---- cards
    if (this.drag?.moved) {
      const target = this.dragPose(this.drag);
      this.drag.card.target = target;
      this.drag.vx *= 0.9;
      this.drag.vy *= 0.9;
      this.drag.card.step(dt, 26);
      const g = this.drag.card.group;
      this.pinch.visible = true;
      this.pinch.quaternion.copy(g.quaternion);
      this.pinch.scale.set(-1, 1, 1).multiplyScalar(g.scale.x / 0.095);
      this.pinch.position.set(0.2, -RATIO / 2 + 0.22, 0).multiplyScalar(g.scale.x).applyQuaternion(g.quaternion).add(g.position);
      this.arm.position.copy(this.pinch.position);
      this.arm.quaternion.copy(this.pinch.quaternion);
      this.arm.scale.copy(this.pinch.scale);
      const up = this.at.set(0, 1, 0).applyQuaternion(g.quaternion);
      this.wrist.setFromNormalAndCoplanarPoint(up, this.tmp.copy(g.position).addScaledVector(up, (-RATIO / 2 - 0.02) * g.scale.x));
    }
    for (const c of this.hand) if (c !== this.drag?.card || !this.drag.moved) c.step(dt);
    for (const c of this.table.values()) c.step(dt);
    for (const c of [...this.leaving]) c.step(dt);

    // ---- people look at whoever has to move, or at their own cards when it is their turn
    const s = this.state;
    for (const [seat, o] of this.seats) {
      o.cards.forEach((c) => c.step(dt));
      const p = o.person;
      p.active = s?.turn === seat;
      if (p.active) p.look = { yaw: 0, pitch: Math.sin(t * 0.7) > 0.4 ? 0.12 : 0.4 };
      else {
        const other = s?.turn != null && s.turn !== s.me ? this.seats.get(s.turn) : undefined;
        const at = other ? other.person.group.position : cam.position;
        const from = p.group.position;
        const yaw = Math.atan2(at.x - from.x, at.z - from.z) - p.group.rotation.y;
        p.look = { yaw: THREE.MathUtils.clamp(Math.atan2(Math.sin(yaw), Math.cos(yaw)), -0.75, 0.75), pitch: other ? 0.05 : -0.04 };
      }
      p.update(dt, t, this.still);
      this.placeLabel(seat, p);
    }
    this.room.tick(this.still ? 0 : t);

    const r = this.renderer;
    if (this.pictures++ % (lively ? 2 : 4) === 0) r.shadowMap.needsUpdate = true;
    r.clear();
    r.render(this.world, cam);
    r.clearDepth();
    if (this.pinch.visible) {
      r.render(this.reach, cam);
      r.clearDepth();
    }
    r.render(this.near, cam);
  };

  private at = new THREE.Vector3();
  private tmp = new THREE.Vector3();
  private placeLabel(seat: number, p: Person): void {
    const el = this.labels.get(seat);
    if (!el) return;
    this.at.set(p.group.position.x, 0.84, p.group.position.z).lerp(new THREE.Vector3(0, TABLE_Y, TRICK_Z), 0.14).project(this.camera);
    const w = this.box.clientWidth;
    const h = this.box.clientHeight;
    const half = el.offsetWidth / 2 + 6;
    const x = THREE.MathUtils.clamp(((this.at.x + 1) / 2) * w, half, w - half);
    el.style.transform = `translate(${x.toFixed(1)}px, ${(((1 - this.at.y) / 2) * h).toFixed(1)}px) translate(-50%, 0)`;
  }

  /** Lowers the resolution, then drops the shadows, when the device cannot keep up. */
  private pace(ms: number, lively: boolean): void {
    if (document.hidden || ms > 400) return;
    this.slow = this.slow * 0.96 + (ms > (lively ? 30 : 52) ? 0.04 : 0);
    if (this.slow < 0.6) return;
    this.slow = 0;
    if (this.ratio > 0.8) {
      this.ratio = Math.max(0.75, this.ratio * 0.78);
      this.resize();
    } else if (this.renderer.shadowMap.enabled) {
      this.renderer.shadowMap.enabled = false;
      this.world.traverse((o) => {
        const m = (o as THREE.Mesh).material;
        for (const x of Array.isArray(m) ? m : m ? [m] : []) x.needsUpdate = true;
      });
    }
  }
}
