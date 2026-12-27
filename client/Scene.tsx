import { useEffect, useRef } from 'react';
import { TableScene, type SceneEvents, type SceneState } from './scene/TableScene';

interface Props extends SceneEvents {
  state: SceneState;
  /** What stands on each opponent's name tag. */
  label: (seat: number) => React.ReactNode;
  /** The device cannot show the 3D table after all. */
  onFail: () => void;
}

/** The 3D table. React describes the game; the scene does the moving. */
export default function Scene({ state, label, onFail, ...events }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const scene = useRef<TableScene | null>(null);
  const tags = useRef(new Map<number, HTMLElement>());
  const latest = useRef({ events, onFail });
  latest.current = { events, onFail };

  useEffect(() => {
    let made: TableScene;
    try {
      made = new TableScene(box.current!, {
        onPlay: (c) => latest.current.events.onPlay(c),
        onReject: () => latest.current.events.onReject(),
        onReorder: (ids) => latest.current.events.onReorder(ids),
        onSettled: (v) => latest.current.events.onSettled(v),
        onWinner: (s) => latest.current.events.onWinner(s),
      });
    } catch (err) {
      console.error(err);
      latest.current.onFail();
      return;
    }
    scene.current = made;
    tags.current.forEach((el, seat) => made.setLabel(seat, el));
    return () => {
      scene.current = null;
      made.dispose();
    };
  }, []);

  useEffect(() => scene.current?.update(state));

  return (
    <div className="scene" ref={box}>
      {state.opponents.map((o) => (
        <div
          key={o.seat}
          className={`name-tag glass ${state.turn === o.seat ? 'turn' : ''}`}
          ref={(el) => {
            if (el) tags.current.set(o.seat, el);
            else tags.current.delete(o.seat);
            scene.current?.setLabel(o.seat, el);
          }}
        >
          {label(o.seat)}
        </div>
      ))}
    </div>
  );
}
