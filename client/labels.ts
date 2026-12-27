import type { Mode, Rank, ResultReason, Suit } from '../src';

export const SUIT_NAME: Record<Suit, string> = { tok: 'Tök', zold: 'Zöld', piros: 'Piros', makk: 'Makk' };

export const RANK_NAME: Record<Rank, string> = {
  ace: 'Ász',
  ten: 'Tízes',
  king: 'Király',
  over: 'Felső',
  under: 'Alsó',
  nine: 'Kilences',
};

export const MODE_INFO: Record<Mode, { title: string; players: number; blurb: string }> = {
  '1v1': { title: '1v1', players: 2, blurb: 'Két játékos. A hívó négy lap után aduttot választ, mindketten 8 lappal játszanak.' },
  '2v1': { title: '2v1', players: 3, blurb: 'Három játékos. A hívó választja az aduttot, és egyedül játszik a másik kettő ellen.' },
  '2v2': { title: '2v2', players: 4, blurb: 'Négy játékos. A hívó megnevez egy lapot, akinél az van, az a titkos társa.' },
};

/** Names of the doublings, in the order they can be said. */
export const KONTRA_NAME = ['Kontra', 'Rekontra', 'Szubkontra', 'Mordkontra'];

export const REASON_TEXT: Record<ResultReason, string> = {
  claim: 'Elég! – megvolt a 66 pont',
  falseClaim: 'Hibás Elég! – nem volt meg a 66 pont',
  lastTrick: 'Senki sem mondott Elég!-et, az utolsó ütés döntött',
  allTricks: 'Csendes durch – minden ütést megnyert',
  snapszerWon: 'A Snapszer sikerült',
  snapszerFailed: 'A Snapszer nem sikerült',
  durkoWon: 'A Durch sikerült',
  durkoFailed: 'A Durch nem sikerült',
  forfeit: 'A hívó feladta a leosztást',
  decider: 'Adutt nélküli döntő kör: az utolsó ütés döntött',
};

export const tricksText = (n: number) => `${n} ütés`;
