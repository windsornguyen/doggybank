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

// Draws the logo's dachshund with a belly that grows with the player's net
// dogfood winnings.

import type {JSX} from 'react';

import {BUY_IN} from '../game/game-defaults.ts';
import {LogoMark} from '../logo.tsx';

import './fat-dachshund.css';

/**
 * The net dogfood winnings, in buy-ins, at which the belly reaches each
 * level after the first. Level 0 is the logo as drawn, for no winnings or a
 * net loss.
 */
const LEVEL_THRESHOLDS_BUY_INS = [0, 1, 3] as const;

/** How fat the belly is: 0 for the logo as drawn, 3 for the fattest. */
export type Fatness = 0 | 1 | 2 | 3;

/**
 * The belly level for `winnings` dogfood chips: the number of thresholds in
 * `LEVEL_THRESHOLDS_BUY_INS` that `winnings / BUY_IN` exceeds.
 */
export function fatness(winnings: number): Fatness {
  const buyIns = winnings / BUY_IN;
  const passed = LEVEL_THRESHOLDS_BUY_INS.filter(
    threshold => buyIns > threshold,
  ).length;
  if (passed === 0 || passed === 1 || passed === 2 || passed === 3) {
    return passed;
  }
  throw new Error(`fatness level ${String(passed)} is out of range`);
}

/** Shows the dachshund at the page's bottom right, fatter for more dogfood winnings. */
export function FatDachshund({
  winnings,
}: {
  readonly winnings: number;
}): JSX.Element {
  const level = fatness(winnings);
  return (
    <figure
      className={`fat-dachshund fat-dachshund--level-${String(level)}`}
      title={`${winnings.toLocaleString()} dogfood chips won`}
    >
      <LogoMark className="fat-dachshund__dog" />
      {/* Same 128 x 128 frame as the logo; the belly hangs between its legs. */}
      <svg
        className="fat-dachshund__dog"
        viewBox="0 0 128 128"
        aria-hidden="true"
        focusable="false"
      >
        <ellipse
          className="fat-dachshund__belly"
          cx="58"
          cy="90"
          rx="34"
          fill="var(--logo-coat)"
        />
      </svg>
      <figcaption className="sr-only">
        {winnings.toLocaleString()} dogfood chips won
      </figcaption>
    </figure>
  );
}
