// Copyright 2026 DeepMind Technologies Limited
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//      http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import {createContext, useContext} from 'react';

import type {
  CatalogueEntry,
  Odds,
  RoomView,
  Viewer,
} from '../contract/contract.ts';
import type {Session} from '../session/use-session.ts';

/** What every panel of a game page shares. */
export interface Game {
  /** The catalogue's entry for the game. */
  readonly entry: CatalogueEntry;
  /** The session the page shows, as `viewer` sees it. */
  readonly session: Session;
  /**
   * Who the page is shown to, for as long as it is open: the oracle in
   * analysis, a seat or a spectator in a game (see bottom-seat.ts).
   */
  readonly viewer: Viewer;
  /** Deals the room's next hand at a table played for chips, and opens it. */
  readonly deal: () => Promise<void>;
  /** Cashes this player out of the room's table, and goes back to the lobby. */
  readonly leave: () => Promise<void>;
  /**
   * The win odds of the shown hand's streets, for the hands this viewer can
   * see; null before a frame arrives.
   */
  readonly odds: () => Promise<Odds | null>;
  /** The room `code` names, as this player sees it. */
  readonly room: (code: string) => Promise<RoomView>;
  /**
   * Lets, or stops letting, the others who played at room `code` seat this
   * player in its dogfood rooms, and answers with the room.
   */
  readonly allowDogfood: (code: string, allowed: boolean) => Promise<RoomView>;
}

/** The game of the page; provided by `GamePage`. */
export const GameContext = createContext<Game | null>(null);

/** The game of the page a panel is in. */
export function useGame(): Game {
  const game = useContext(GameContext);
  if (game === null) throw new Error('useGame is called outside a GamePage.');
  return game;
}
