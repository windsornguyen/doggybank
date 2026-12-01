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

// The dogfood pocket: a button in the page's bottom right corner that opens a
// side panel with everything about dogfood, away from the tables for chips.

import {XIcon} from 'lucide-react';
import {
  type JSX,
  type SyntheticEvent,
  useCallback,
  useEffect,
  useState,
} from 'react';

import {Button} from '@/components/ui/button';
import {Checkbox} from '@/components/ui/checkbox';
import {Input} from '@/components/ui/input';
import {Table, TableBody, TableCell, TableRow} from '@/components/ui/table';

import type {DogfoodPanel, Frame} from '../contract/contract.ts';
import {openRoom} from '../game/game-page.tsx';
import type {SessionClient} from '../session/client.ts';
import {originLabel, tableLabel} from '../table-label.ts';

import './dogfood-pocket.css';

const ROOM_CODE_LENGTH = 6;
const GAME = 'doggybank';

// What the panel shows: the dogfood view and the player's own name.
type Pocket = Readonly<{panel: DogfoodPanel; name: string | null}>;

/** Shows the dogfood button, and the side panel it opens. */
export function DogfoodPocket({
  client,
  onOpen,
}: {
  readonly client: SessionClient;
  readonly onOpen: (frame: Frame) => void;
}): JSX.Element {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return undefined;
    const close = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', close);
    return () => {
      window.removeEventListener('keydown', close);
    };
  }, [open]);

  return (
    <>
      <button
        type="button"
        className="dogfood-pocket__button"
        aria-expanded={open}
        aria-controls="dogfood-pocket"
        onClick={() => {
          setOpen(!open);
        }}
      >
        <img src="/landing/dogfood.webp" alt="Dogfood" />
      </button>
      {open && (
        <aside
          id="dogfood-pocket"
          className="dogfood-pocket__panel"
          aria-label="Dogfood"
        >
          <div className="flex items-center justify-between">
            <h2 className="dogfood-pocket__title">Dogfood</h2>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label="Close dogfood"
              onClick={() => {
                setOpen(false);
              }}
            >
              <XIcon />
            </Button>
          </div>
          <PocketBody client={client} onOpen={onOpen} />
        </aside>
      )}
    </>
  );
}

function PocketBody({
  client,
  onOpen,
}: {
  readonly client: SessionClient;
  readonly onOpen: (frame: Frame) => void;
}): JSX.Element {
  const [pocket, setPocket] = useState<Pocket | null>(null);
  const [error, setError] = useState<string | null>(null);
  const report = useCallback((caught: unknown) => {
    setError(caught instanceof Error ? caught.message : String(caught));
  }, []);
  const refresh = useCallback(() => {
    Promise.all([client.dogfood(), client.me()]).then(([panel, me]) => {
      setPocket({panel, name: me.name});
    }, report);
  }, [client, report]);
  useEffect(refresh, [refresh]);

  function act(action: Promise<unknown>): void {
    setError(null);
    action.then(refresh, report);
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        Play a room again for dogfood chips. No account&apos;s chips move, and
        there is nothing to cash out.
      </p>
      {pocket !== null && (
        <p className="text-sm">
          Net dogfood winnings: {signed(pocket.panel.winnings)}
        </p>
      )}
      <Summon client={client} onOpen={onOpen} onRefused={report} />
      {pocket !== null && (
        <>
          <DogfoodTables
            client={client}
            pocket={pocket}
            onLeave={code => {
              act(client.leave(code));
            }}
          />
          <AllowList
            pocket={pocket}
            onAllow={(code, allowed) => {
              act(client.allowDogfood(code, allowed));
            }}
          />
        </>
      )}
      {error !== null && <p role="alert">{error}</p>}
    </div>
  );
}

// The dogfood tables the player sits at, each to open or leave.
function DogfoodTables({
  client,
  pocket,
  onLeave,
}: {
  readonly client: SessionClient;
  readonly pocket: Pocket;
  readonly onLeave: (code: string) => void;
}): JSX.Element {
  return (
    <section className="flex flex-col gap-1">
      <h3 className="dogfood-pocket__heading">Your dogfood tables</h3>
      {pocket.panel.tables.length === 0 ? (
        <p className="text-sm text-muted-foreground">None yet.</p>
      ) : (
        <Table>
          <TableBody>
            {pocket.panel.tables.map(table => (
              <TableRow key={table.code}>
                <TableCell className="whitespace-normal">
                  {tableLabel(table, pocket.name)}
                </TableCell>
                <TableCell>
                  <div className="flex justify-end gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        void openRoom(client, GAME, table.code);
                      }}
                    >
                      Open
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        onLeave(table.code);
                      }}
                    >
                      Leave
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </section>
  );
}

// The rooms for chips the player played, each with its "allow dogfooding" box.
function AllowList({
  pocket,
  onAllow,
}: {
  readonly pocket: Pocket;
  readonly onAllow: (code: string, allowed: boolean) => void;
}): JSX.Element {
  return (
    <section className="flex flex-col gap-1">
      <h3 className="dogfood-pocket__heading">Allow dogfooding</h3>
      <p className="text-sm text-muted-foreground">
        The other players at a ticked table may seat you in a dogfood room.
        Untick it to leave before the next hand.
      </p>
      {pocket.panel.origins.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Play a hand at a table for chips first.
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {pocket.panel.origins.map(origin => (
            <li key={origin.code} className="flex items-center gap-2">
              <Checkbox
                id={`allow-${origin.code}`}
                checked={origin.allowed}
                onCheckedChange={checked => {
                  onAllow(origin.code, checked === true);
                }}
              />
              <label htmlFor={`allow-${origin.code}`} className="text-sm">
                {originLabel(origin, pocket.name)}
              </label>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// Replays a room for dogfood chips with every player who allows it, and
// opens its first hand.
function Summon({
  client,
  onOpen,
  onRefused,
}: {
  readonly client: SessionClient;
  readonly onOpen: (frame: Frame) => void;
  readonly onRefused: (caught: unknown) => void;
}): JSX.Element {
  const [code, setCode] = useState('');
  const [pending, setPending] = useState(false);

  async function summon(event: SyntheticEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setPending(true);
    try {
      onOpen(await client.summon(code));
    } catch (caught) {
      onRefused(caught);
    } finally {
      setPending(false);
    }
  }

  return (
    <form
      className="flex gap-2"
      onSubmit={event => {
        void summon(event);
      }}
    >
      <Input
        aria-label="Room code to dogfood"
        placeholder="Room code to dogfood"
        maxLength={ROOM_CODE_LENGTH}
        value={code}
        onChange={event => {
          setCode(event.target.value.toUpperCase());
        }}
      />
      <Button
        type="submit"
        disabled={pending || code.length !== ROOM_CODE_LENGTH}
      >
        Dogfood
      </Button>
    </form>
  );
}

// "+900", "-40" or "0".
function signed(chips: number): string {
  return chips > 0 ? `+${chips.toLocaleString()}` : chips.toLocaleString();
}
