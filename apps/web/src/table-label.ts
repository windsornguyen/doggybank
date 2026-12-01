// Copyright 2026 Doggybank contributors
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

// Names a table row by its code, who plays there and the chips in front of
// the player.

import type {DogfoodOrigin, TableSeat} from './contract/contract.ts';

// What the table shows for an account that chose no name.
const UNNAMED = 'a player';

/** "windsy vs Helen": the opponents' names, then the player's own. */
export function matchup(
  opponents: ReadonlyArray<string | null>,
  name: string | null,
): string {
  const others = opponents.map(opponent => opponent ?? UNNAMED);
  const you = name ?? 'you';
  if (others.length === 0) return `${you}, waiting for players`;
  return `${others.join(', ')} vs ${you}`;
}

/** "Table K7QW3P · windsy vs Helen · 240 chips". */
export function tableLabel(seat: TableSeat, name: string | null): string {
  const chips = seat.dogfood ? 'dogfood chips' : 'chips';
  return [
    `Table ${seat.code}`,
    matchup(seat.opponents, name),
    `${seat.stack.toLocaleString()} ${chips}`,
  ].join(' · ');
}

/** "Table K7QW3P · windsy vs Helen", for a room the player can dogfood. */
export function originLabel(
  origin: DogfoodOrigin,
  name: string | null,
): string {
  return `Table ${origin.code} · ${matchup(origin.opponents, name)}`;
}
