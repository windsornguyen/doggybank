import {useContext, useEffect, useEffectEvent, useState} from 'react';

import type {Odds} from '../../contract/contract.ts';
import {GameContext} from '../../game/game-context.ts';

/** Each street's name, by the cards on its board. */
const STREET_BY_CARDS: Record<number, string> = {
  0: 'Preflop',
  3: 'Flop',
  4: 'Turn',
  5: 'River',
};
const CARD_CHARACTERS = 2;

/**
 * The win odds of the hand shown, fetched again when it reaches a new street
 * or ends. A reply for an earlier key is dropped, so a slow answer never
 * replaces a newer one. Null outside a game page and until the first reply.
 */
export function useOdds(
  sessionId: string,
  boardCards: number,
  ended: boolean,
): Odds | null {
  const game = useContext(GameContext);
  // The page rebuilds `game` every render, so the fetch reads the latest one
  // and only a new key asks again.
  const fetchOdds = useEffectEvent(
    (): Promise<Odds | null> => game?.odds() ?? Promise.resolve(null),
  );
  const key = `${sessionId}:${String(boardCards)}:${String(ended)}`;
  const [shown, setShown] = useState<{key: string; odds: Odds | null}>({
    key: '',
    odds: null,
  });
  useEffect(() => {
    let current = true;
    void fetchOdds().then(
      odds => {
        if (current) setShown({key, odds});
      },
      () => {
        if (current) setShown({key, odds: null});
      },
    );
    return () => {
      current = false;
    };
  }, [key]);
  // Until this street's reply lands, show nothing rather than the last hand's odds.
  return shown.key === key ? shown.odds : null;
}

/** `seat`'s odds on the latest street, or undefined when the viewer cannot see its hand. */
export function latestOdds(
  odds: Odds | null,
  seat: number,
): number | undefined {
  const last = odds?.streets.at(-1);
  const equity = last?.equities[seat];
  return typeof equity === 'number' ? equity : undefined;
}

/** Each street's name and the seats' odds there, once at least two hands were shown. */
export function oddsByStreet(
  odds: Odds | null,
): Array<{street: string; equities: ReadonlyArray<number | null>}> {
  const streets = odds?.streets ?? [];
  const shown = streets.some(
    street => street.equities.filter(equity => equity !== null).length > 1,
  );
  if (!shown) return [];
  return streets.map(street => ({
    street: STREET_BY_CARDS[street.board.length / CARD_CHARACTERS] ?? '',
    equities: street.equities,
  }));
}
