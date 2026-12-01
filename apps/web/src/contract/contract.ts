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

// Generated from apps/server/src/doggybank_server/contract.schema.json by
// scripts/generate-contract.ts. Do not edit; run pnpm generate:contract.

import * as z from 'zod';

/**
 * One holder of chips.
 *
 * Attributes:
 *   id: The player's id, `treasury`, or `room:<code>` for a table.
 *   email: The player's email; null for the treasury and tables.
 *   kind: The player's listing kind; null for the treasury and tables.
 *   balance: The chips it holds.
 */
export const Account = z.object({
  id: z.string(),
  email: z.string().nullable(),
  kind: z.string().nullable(),
  balance: z.int(),
});
export type Account = z.infer<typeof Account>;

/**
 * Every holder of chips, the largest balance first.
 *
 * Attributes:
 *   supply: Every chip there is, which the balances always sum to.
 *   accounts: The holders.
 */
export const Accounts = z.object({
  supply: z.int(),
  accounts: z.array(Account),
});
export type Accounts = z.infer<typeof Accounts>;

/**
 * A legal action at a position.
 *
 * Attributes:
 *   id: The OpenSpiel action id, which a client sends to play it.
 *   label: The game's text for the action.
 */
export const Action = z.object({
  id: z.int(),
  label: z.string(),
});
export type Action = z.infer<typeof Action>;

/**
 * Any JSON value.
 */
export const JsonValue = z.unknown();
export type JsonValue = z.infer<typeof JsonValue>;

/**
 * What a game's adapter says about one legal action, for its renderer.
 *
 * Attributes:
 *   id: The legal action's OpenSpiel id.
 *   hint: The adapter's description of the action, such as the card it plays
 *     or the cells it joins.
 */
export const ActionHint = z.object({
  id: z.int(),
  hint: JsonValue,
});
export type ActionHint = z.infer<typeof ActionHint>;

/**
 * Lets controllers play their seats.
 *
 * Play stops when a human seat or an exposed chance node must act, the game
 * ends, a controller fails, or `max_plies` seat actions have been applied.
 * Under the `auto` policy, chance outcomes are sampled as they come and do
 * not count.
 *
 * One request holds its session until play stops, so play is bounded.
 *
 * Attributes:
 *   max_plies: The most seat actions to apply, from 1 to 1000, or null for
 *     1000.
 */
export const Advance = z.object({
  max_plies: z.int().nullable(),
});
export type Advance = z.infer<typeof Advance>;

/**
 * Plays an action for the seat to move.
 *
 * Attributes:
 *   action: The OpenSpiel action id, one of the frame's `legal_actions`.
 *   ply: The position to play at, the `ply` of the frame the action was
 *     chosen from: null, or `num_plies`, for the live position. An earlier
 *     ply plays from that position and takes back every later ply, as only
 *     an omniscient viewer may.
 */
export const ApplyAction = z.object({
  action: z.int(),
  ply: z.int().nullable(),
});
export type ApplyAction = z.infer<typeof ApplyAction>;

/**
 * Chooses the outcome at a chance node under the `expose` policy.
 *
 * Attributes:
 *   outcome: The OpenSpiel action id, one of the frame's `chance_outcomes`.
 *   ply: The position to choose at, as for `ApplyAction`.
 */
export const ApplyChanceOutcome = z.object({
  outcome: z.int(),
  ply: z.int().nullable(),
});
export type ApplyChanceOutcome = z.infer<typeof ApplyChanceOutcome>;

/**
 * One action of a bot's policy, with the probability it gave it.
 *
 * Attributes:
 *   action: The OpenSpiel action id, a legal action where the bot chose.
 *     The schema's type admits null, but a history entry carries a bot
 *     output only when its own action is given, and then every policy
 *     entry's action is given too, so no frame holds a null one.
 *   label: The game's text for the action.
 *   prob: The probability the bot gave the action, in [0, 1].
 */
export const PolicyEntry = z.object({
  action: z.int().nullable(),
  label: z.string(),
  prob: z.number(),
});
export type PolicyEntry = z.infer<typeof PolicyEntry>;

/**
 * What a bot said about one of its choices, beyond the action.
 *
 * Attributes:
 *   policy: The bot's probabilities over the legal actions where it chose,
 *     most probable first, each action at most once; empty when it gave
 *     none. Their sum is at most 1, as a bot may give only its likeliest
 *     actions. Either every entry has its action or none does.
 *   value: The bot's estimate of the position's value for its seat, or null
 *     when it gave none.
 *   decided_by: What part of the bot made the choice, such as `network`,
 *     `search`, `scripted` or `forced`; null when it did not say.
 */
export const BotOutput = z.object({
  policy: z.array(PolicyEntry),
  value: z.number().nullable(),
  decided_by: z.string().nullable(),
});
export type BotOutput = z.infer<typeof BotOutput>;

/**
 * A kind of agent that can play a seat.
 *
 * Attributes:
 *   name: The stable identifier used in requests and in `SeatView.controller`.
 *   label: The human-readable name.
 *   config_schema: A JSON Schema object that a seat's `config` for this
 *     controller must satisfy; `{}` when it takes no settings. Each of its
 *     `properties` gives a setting's `type`, `default` and constraints; a
 *     setting listed in its `required` has no `default`, and a seat must be
 *     given it.
 *   unavailable_reason: Why the controller cannot play the session's game;
 *     null when it can. A seat is never played by a controller with a
 *     reason.
 */
export const Controller = z.object({
  name: z.string(),
  label: z.string(),
  config_schema: z.record(z.string(), JsonValue),
  unavailable_reason: z.string().nullable(),
});
export type Controller = z.infer<typeof Controller>;

/**
 * How chance nodes are resolved.
 *
 * Attributes:
 *   AUTO: The server samples each outcome from a seeded generator.
 *   EXPOSE: The client chooses each outcome; in a game that hides
 *     information, only from the oracle view.
 */
export const ChancePolicy = z.enum(['auto', 'expose']);
export type ChancePolicy = z.infer<typeof ChancePolicy>;

/**
 * What the server can do, independent of any one game.
 *
 * Attributes:
 *   controllers: Every registered controller, starting with the human one.
 *   chance_policies: The chance policies the server accepts.
 */
export const Capabilities = z.object({
  controllers: z.array(Controller),
  chance_policies: z.array(ChancePolicy),
});
export type Capabilities = z.infer<typeof Capabilities>;

/**
 * How players move, as the game declares it.
 *
 * Attributes:
 *   SEQUENTIAL: One player acts at a time.
 *   SIMULTANEOUS: Players act together; served through the turn-based wrapper.
 *   MEAN_FIELD: A mean-field game.
 */
export const Dynamics = z.enum(['sequential', 'simultaneous', 'mean_field']);
export type Dynamics = z.infer<typeof Dynamics>;

/**
 * How the game uses chance, as the game declares it.
 *
 * Attributes:
 *   DETERMINISTIC: The game has no chance nodes.
 *   EXPLICIT_STOCHASTIC: Chance nodes list their outcomes and probabilities.
 *   SAMPLED_STOCHASTIC: Chance outcomes are sampled inside the state.
 */
export const ChanceMode = z.enum([
  'deterministic',
  'explicit_stochastic',
  'sampled_stochastic',
]);
export type ChanceMode = z.infer<typeof ChanceMode>;

/**
 * What the players observe, as the game declares it.
 *
 * Attributes:
 *   ONE_SHOT: A one-shot game.
 *   PERFECT_INFORMATION: Every player observes the full state.
 *   IMPERFECT_INFORMATION: Some state is hidden from some players.
 */
export const Information = z.enum([
  'one_shot',
  'perfect_information',
  'imperfect_information',
]);
export type Information = z.infer<typeof Information>;

/**
 * The type of a game parameter's value.
 *
 * Attributes:
 *   BOOL: A boolean.
 *   INT: An integer.
 *   FLOAT: A real number.
 *   STRING: A string.
 */
export const ParameterType = z.enum(['bool', 'int', 'float', 'string']);
export type ParameterType = z.infer<typeof ParameterType>;

/**
 * Which values a game parameter admits.
 *
 * Attributes:
 *   FREE: Any value of its type.
 *   RANGE: A number between `minimum` and `maximum`, inclusive.
 *   CHOICE: One of `choices`.
 */
export const ParameterKind = z.enum(['free', 'range', 'choice']);
export type ParameterKind = z.infer<typeof ParameterKind>;

/**
 * A game parameter, as a client needs it to offer the parameter.
 *
 * Attributes:
 *   name: The parameter's name, a key of a session's `parameters`.
 *   type: The type of the parameter's value.
 *   kind: Which values the parameter admits.
 *   default: The value the game uses when none is given.
 *   minimum: The least admitted value when `kind` is `range`, otherwise null.
 *   maximum: The greatest admitted value when `kind` is `range`, otherwise
 *     null.
 *   choices: The admitted values when `kind` is `choice`, otherwise null.
 *   description: What the parameter controls, or null when the game does not
 *     say.
 */
export const ParameterSpec = z.object({
  name: z.string(),
  type: ParameterType,
  kind: ParameterKind,
  default: z.union([z.boolean(), z.int(), z.number(), z.string()]),
  minimum: z.number().nullable(),
  maximum: z.number().nullable(),
  choices: z
    .array(z.union([z.boolean(), z.int(), z.number(), z.string()]))
    .nullable(),
  description: z.string().nullable(),
});
export type ParameterSpec = z.infer<typeof ParameterSpec>;

/**
 * A game the server knows, and whether it can serve it.
 *
 * Attributes:
 *   name: The game's short name, which a client sends to create a session.
 *   long_name: The game's display name.
 *   dynamics: How players move.
 *   chance_mode: How the game uses chance.
 *   information: What the players observe.
 *   min_seats: The fewest seats the game supports.
 *   max_seats: The most seats the game supports.
 *   num_players: The number of seats the game has with its default
 *     parameters, between `min_seats` and `max_seats`; null when not
 *     loadable.
 *   parameters: The game's parameters, ordered by name.
 *   loadable: Whether the server can serve the game.
 *   unavailable_reason: Why the server cannot serve the game; null when
 *     loadable.
 *   controllers: The `Controller.name`s that can play the game with its
 *     default parameters; empty when not loadable.
 *   renderer: The renderer its frames name in `Presentation.renderer`, from
 *     the game's registered adapter: the board a client draws it with, if
 *     the client has that renderer. Null for a game with no adapter, and for
 *     one that is not loadable; such a game is shown as its text.
 */
export const CatalogueEntry = z.object({
  name: z.string(),
  long_name: z.string(),
  dynamics: Dynamics,
  chance_mode: ChanceMode,
  information: Information,
  min_seats: z.int(),
  max_seats: z.int(),
  num_players: z.int().nullable(),
  parameters: z.array(ParameterSpec),
  loadable: z.boolean(),
  unavailable_reason: z.string().nullable(),
  controllers: z.array(z.string()),
  renderer: z.string().nullable(),
});
export type CatalogueEntry = z.infer<typeof CatalogueEntry>;

/**
 * Every game the server knows.
 *
 * Attributes:
 *   games: One entry per game, ordered by name.
 */
export const Catalogue = z.object({
  games: z.array(CatalogueEntry),
});
export type Catalogue = z.infer<typeof Catalogue>;

/**
 * A chance outcome at a chance node.
 *
 * Attributes:
 *   id: The OpenSpiel action id, which a client sends to choose it.
 *   label: The game's text for the outcome.
 *   probability: The outcome's probability, in (0, 1].
 */
export const ChanceOutcome = z.object({
  id: z.int(),
  label: z.string(),
  probability: z.number(),
});
export type ChanceOutcome = z.infer<typeof ChanceOutcome>;

/**
 * Why a seat's controller stopped playing.
 *
 * Attributes:
 *   error: The name of the exception the controller raised.
 *   message: The exception's message; null for every viewer that is not
 *     omniscient, the failing seat included, since the message may describe
 *     any seat's private state.
 */
export const ControllerFailure = z.object({
  error: z.string(),
  message: z.string().nullable(),
});
export type ControllerFailure = z.infer<typeof ControllerFailure>;

/**
 * Who plays a seat.
 *
 * Attributes:
 *   controller: The `Controller.name` to play the seat.
 *   config: The controller's settings, satisfying its `config_schema`.
 *   autoplay: Whether the server plays the seat's moves as soon as it is to
 *     move. Must be false for a human seat.
 */
export const SeatConfig = z.object({
  controller: z.string(),
  config: z.record(
    z.string(),
    z.union([z.boolean(), z.int(), z.number(), z.string()]),
  ),
  autoplay: z.boolean(),
});
export type SeatConfig = z.infer<typeof SeatConfig>;

/**
 * Starts a session.
 *
 * Attributes:
 *   game: The game's short name.
 *   parameters: Game parameters; omitted ones take their defaults.
 *   seats: Who plays each seat, in seat order, one per seat of the game.
 *   chance_policy: How chance nodes are resolved.
 *   seed: The chance generator's seed, a non-negative integer, or null for
 *     the server to choose one.
 */
export const CreateSession = z.object({
  game: z.string(),
  parameters: z.record(
    z.string(),
    z.union([z.boolean(), z.int(), z.number(), z.string()]),
  ),
  seats: z.array(SeatConfig),
  chance_policy: ChancePolicy,
  seed: z.int().nullable(),
});
export type CreateSession = z.infer<typeof CreateSession>;

/**
 * Deals a room's next hand.
 *
 * Attributes:
 *   after: The id of the hand the player saw finish. When the room has dealt
 *     a newer one, the answer is that hand, so players who ask together all
 *     land on the same one.
 */
export const Deal = z.object({
  after: z.string(),
});
export type Deal = z.infer<typeof Deal>;

/**
 * Lets, or stops letting, the other players at a room seat you in its dogfood rooms.
 *
 * Attributes:
 *   allowed: True to allow dogfooding, false to withdraw it before the next hand.
 */
export const DogfoodConsent = z.object({
  allowed: z.boolean(),
});
export type DogfoodConsent = z.infer<typeof DogfoodConsent>;

/**
 * A room played for chips that the player may allow dogfooding at.
 *
 * Attributes:
 *   code: The room's code.
 *   opponents: The names of everyone else who played or sits there, the
 *     first to arrive first; null for an account without a name.
 *   allowed: Whether the player allows dogfooding there.
 */
export const DogfoodOrigin = z.object({
  code: z.string(),
  opponents: z.array(z.string().nullable()),
  allowed: z.boolean(),
});
export type DogfoodOrigin = z.infer<typeof DogfoodOrigin>;

/**
 * A table a player sits at, and the chips in front of them there.
 *
 * Attributes:
 *   code: The room's code.
 *   stack: The player's chips at its table.
 *   dogfood: Whether the stack is dogfood chips, which no account holds and
 *     leaving never cashes out.
 *   opponents: The names of everyone else who played or sits at the table,
 *     the first to arrive first; null for an account without a name.
 */
export const TableSeat = z.object({
  code: z.string(),
  stack: z.int(),
  dogfood: z.boolean(),
  opponents: z.array(z.string().nullable()),
});
export type TableSeat = z.infer<typeof TableSeat>;

/**
 * Everything about dogfood for the signed-in player.
 *
 * Attributes:
 *   winnings: Their net dogfood chips over every finished dogfood hand.
 *   tables: The dogfood tables they sit at, the earliest first.
 *   origins: The rooms played for chips where they played a hand, the latest
 *     played first, at most `ORIGINS_SHOWN`.
 */
export const DogfoodPanel = z.object({
  winnings: z.int(),
  tables: z.array(TableSeat),
  origins: z.array(DogfoodOrigin),
});
export type DogfoodPanel = z.infer<typeof DogfoodPanel>;

/**
 * Why a request was refused.
 *
 * Attributes:
 *   BAD_REQUEST: The request is malformed.
 *   NOT_FOUND: The session, game, seat or ply does not exist.
 *   METHOD_NOT_ALLOWED: The path exists but does not accept the method.
 *   GAME_UNAVAILABLE: The game cannot be served; its catalogue entry says why.
 *   VIEWER_UNAVAILABLE: The game cannot build a frame for the viewer.
 *   NOT_YOUR_TURN: The viewer may not choose the next action.
 *   ILLEGAL_ACTION: The action is not legal at the position.
 *   CONTROLLER_UNAVAILABLE: The controller cannot play the game, or its
 *     settings do not satisfy its `config_schema`.
 *   CONTROLLER_FAILED: A seat's controller failed and the session is paused.
 *   NOTHING_TO_UNDO: The live game has no action to undo.
 *   UNAUTHORIZED: The request names no signed-in player.
 *   ROOM_FULL: Every human seat of the room is taken.
 *   FORBIDDEN: The player may not make the request.
 *   INSUFFICIENT_CHIPS: The account holds fewer chips than the request moves.
 *   TABLE_NOT_READY: The room cannot deal its next hand yet.
 *   LEDGER_UNAVAILABLE: The server keeps no ledger, so it cannot stake chips.
 */
export const ErrorCode = z.enum([
  'bad_request',
  'not_found',
  'method_not_allowed',
  'game_unavailable',
  'viewer_unavailable',
  'not_your_turn',
  'illegal_action',
  'controller_unavailable',
  'controller_failed',
  'nothing_to_undo',
  'unauthorized',
  'room_full',
  'forbidden',
  'insufficient_chips',
  'table_not_ready',
  'ledger_unavailable',
]);
export type ErrorCode = z.infer<typeof ErrorCode>;

/**
 * A refused request.
 *
 * Attributes:
 *   code: Why the request was refused.
 *   message: A human-readable explanation, safe to show the requester: it
 *     never holds state the requester may not see.
 *   seat: The seat the refusal concerns, or null.
 *   ply: The index of the history entry the refusal concerns, or null.
 */
export const Error = z.object({
  code: ErrorCode,
  message: z.string(),
  seat: z.int().nullable(),
  ply: z.int().nullable(),
});
export type Error = z.infer<typeof Error>;

/**
 * The fixed properties of a session.
 *
 * Attributes:
 *   id: The session's identifier.
 *   game: The game's short name.
 *   parameters: The game's parameters, defaults included.
 *   num_seats: The number of seats.
 *   chance_policy: How chance nodes are resolved.
 *   turn_based: Whether a simultaneous game is served through the turn-based
 *     wrapper, which has its seats act one after another.
 *   hides_information: Whether some seat may not see the full state. When
 *     false, every viewer is omniscient.
 *   seed: The chance generator's seed; null for every viewer but the oracle,
 *     since it determines every chance outcome to come.
 *   controllers: The controllers that can play a seat of this game.
 *   code: The room code another player joins the session with.
 *   staked: Whether the hand is played for chips: every seat is a player's,
 *     each stack is chips they bought in with, and no one takes back,
 *     resets or changes the hand.
 *   next: The id of the room's next hand once it is dealt, else null.
 */
export const SessionInfo = z.object({
  id: z.string(),
  game: z.string(),
  parameters: z.record(
    z.string(),
    z.union([z.boolean(), z.int(), z.number(), z.string()]),
  ),
  num_seats: z.int(),
  chance_policy: ChancePolicy,
  turn_based: z.boolean(),
  hides_information: z.boolean(),
  seed: z.int().nullable(),
  controllers: z.array(Controller),
  code: z.string(),
  staked: z.boolean(),
  next: z.string().nullable(),
});
export type SessionInfo = z.infer<typeof SessionInfo>;

/**
 * Who a frame is built for.
 *
 * Attributes:
 *   SEAT: A player, who sees what that player may observe.
 *   SPECTATOR: A watcher in no seat, who sees only public state.
 *   ORACLE: An omniscient observer, who sees the full state.
 */
export const ViewerKind = z.enum(['seat', 'spectator', 'oracle']);
export type ViewerKind = z.infer<typeof ViewerKind>;

/**
 * The audience a frame is built for.
 *
 * Attributes:
 *   kind: Whether the viewer holds a seat, watches, or sees everything.
 *   seat: The viewer's seat when `kind` is `seat`, otherwise null.
 */
export const Viewer = z.object({
  kind: ViewerKind,
  seat: z.int().nullable(),
});
export type Viewer = z.infer<typeof Viewer>;

/**
 * The state of a session's live game.
 *
 * Attributes:
 *   PLAYING: The game is in progress.
 *   PAUSED: A seat's controller failed; play resumes only after an undo, a
 *     reset or a change of that seat's controller. A seat whose controller
 *     could not be built (`SeatStatus.UNAVAILABLE`) resumes only after a
 *     change of its controller.
 *   TERMINAL: The game is over.
 */
export const SessionStatus = z.enum(['playing', 'paused', 'terminal']);
export type SessionStatus = z.infer<typeof SessionStatus>;

/**
 * Whether a seat's controller is ready to play.
 *
 * Attributes:
 *   READY: The controller is built and plays the seat; a human seat is always
 *     ready.
 *   PREPARING: The server is building the controller, which can take a while
 *     (a trained model loads and warms up). The seat does not move until it
 *     is ready; then autoplay goes on.
 *   UNAVAILABLE: The controller could not be built, or was not built within
 *     the build budget. The seat has a `failure`, so the session is paused
 *     until the seat is given a controller again.
 */
export const SeatStatus = z.enum(['ready', 'preparing', 'unavailable']);
export type SeatStatus = z.infer<typeof SeatStatus>;

/**
 * One seat of a session.
 *
 * Attributes:
 *   seat: The seat index, which is the OpenSpiel player id.
 *   controller: The `Controller.name` playing the seat.
 *   config: The controller's settings, satisfying its `config_schema`.
 *     Every viewer receives them, so they hold no secret.
 *   autoplay: Whether the server plays the seat's moves as soon as it is to
 *     move, rather than on an advance request. Never true for a human seat.
 *   failure: Why the controller failed, or null while it plays.
 *   status: Whether the controller is ready, being built, or could not be
 *     built.
 *   message: Why the seat is not ready, for every viewer: what the server is
 *     doing while it is `preparing`, or why it is `unavailable`; null when it
 *     is `ready`, and optional while it is `preparing`.
 *   notice: The controller's short note about its latest choice, such as
 *     something it recovered from; null when it gave none. Only the seat's
 *     own viewer and omniscient viewers receive it. It has no effect on play.
 *   taken: Whether a player holds the seat.
 *   name: The name the holding player chose for their account; null while no
 *     one holds the seat.
 */
export const SeatView = z.object({
  seat: z.int(),
  controller: z.string(),
  config: z.record(
    z.string(),
    z.union([z.boolean(), z.int(), z.number(), z.string()]),
  ),
  autoplay: z.boolean(),
  failure: ControllerFailure.nullable(),
  status: SeatStatus,
  message: z.string().nullable(),
  notice: z.string().nullable(),
  taken: z.boolean(),
  name: z.string().nullable(),
});
export type SeatView = z.infer<typeof SeatView>;

/**
 * Who acts at a position.
 *
 * Attributes:
 *   SEAT: A seat chooses the next action.
 *   CHANCE: Chance chooses the next action.
 *   TERMINAL: The game is over and nobody acts.
 */
export const MoverKind = z.enum(['seat', 'chance', 'terminal']);
export type MoverKind = z.infer<typeof MoverKind>;

/**
 * Who acts at a position.
 *
 * Attributes:
 *   kind: Whether a seat or chance acts, or the game is over.
 *   seat: The acting seat when `kind` is `seat`, otherwise null.
 */
export const ToMove = z.object({
  kind: MoverKind,
  seat: z.int().nullable(),
});
export type ToMove = z.infer<typeof ToMove>;

/**
 * One action of the live game, as the viewer may see it.
 *
 * Attributes:
 *   seat: The seat that acted, or null for a chance outcome.
 *   action: The OpenSpiel action id, or null when withheld from the viewer.
 *   label: The game's text for the action, or null when withheld.
 *   rewards: Each seat's reward for the action, in seat order, or null when
 *     withheld.
 *   public_label: What every viewer may read of a withheld action, as the
 *     game's adapter says, such as a card discarded face up; null when the
 *     action is shown in full or wholly hidden.
 *   bot_output: What the seat's controller said about the action: its
 *     policy, value and what decided it. It goes with the action in full: to
 *     an omniscient viewer and to the seat's own, and null for any other
 *     viewer, since in a game that hides information a bot's policy, value
 *     and what decided its move all follow from its hand. Null also when the
 *     controller said nothing.
 */
export const HistoryEntry = z.object({
  seat: z.int().nullable(),
  action: z.int().nullable(),
  label: z.string().nullable(),
  rewards: z.array(z.number()).nullable(),
  public_label: z.string().nullable(),
  bot_output: BotOutput.nullable(),
});
export type HistoryEntry = z.infer<typeof HistoryEntry>;

/**
 * A position as the game's adapter presents it to one viewer.
 *
 * Attributes:
 *   renderer: The name of the client renderer that draws the view.
 *   view: The adapter's view of the position, holding only what the viewer
 *     may see.
 *   actions: The adapter's hints for the legal actions, each naming an action
 *     of the frame's `legal_actions` at most once; null exactly when the
 *     frame's `legal_actions` is null.
 */
export const Presentation = z.object({
  renderer: z.string(),
  view: JsonValue,
  actions: z.array(ActionHint).nullable(),
});
export type Presentation = z.infer<typeof Presentation>;

/**
 * A position of a session, built for one viewer.
 *
 * A frame is live when `ply == num_plies`, and a replay of an earlier position
 * otherwise. A seat acts at the live position; an omniscient viewer may also
 * play from a replay, which takes back the plies after it.
 *
 * Attributes:
 *   session: The session's fixed properties.
 *   viewer: The audience the frame is built for.
 *   omniscient: Whether the viewer sees the full state: exactly when the
 *     viewer is the oracle or the game hides nothing
 *     (`session.hides_information` is false).
 *   status: The state of the session's live game.
 *   seats: Every seat, in seat order.
 *   ply: The number of actions, chance outcomes included, applied to reach
 *     this position.
 *   num_plies: The number of actions in the live game.
 *   to_move: Who acts at this position.
 *   legal_actions: The actions the acting seat may choose; empty where no
 *     seat acts and, for a viewer that is not omniscient, on a replay; null
 *     when withheld from the viewer.
 *   chance_outcomes: The outcomes the client may choose at a chance node under
 *     the `expose` policy; empty otherwise, null when withheld from the viewer.
 *   history: Every action of the live game, in order, as the viewer may see
 *     it.
 *   rewards: Each seat's reward for the action that reached this position, in
 *     seat order; null at the initial position or when that action is
 *     withheld from the viewer.
 *   returns: Each seat's return, in seat order, at a terminal position;
 *     otherwise null.
 *   state_text: The full state as text; null unless `omniscient`.
 *   observation_text: The viewer's observation as text; null unless the viewer
 *     holds a seat and the game provides observations.
 *   information_state_text: The viewer's information state as text; null
 *     unless the viewer holds a seat and the game provides information states.
 *   struct: The full state as the game's structured JSON; null unless
 *     `omniscient` and the game provides it.
 *   observation_struct: The viewer's observation as the game's structured
 *     JSON; null unless the viewer holds a seat and the game provides
 *     observation structs.
 *   presentation: The position as the game's adapter presents it to the
 *     viewer; null when no adapter is registered for the game.
 */
export const Frame = z.object({
  session: SessionInfo,
  viewer: Viewer,
  omniscient: z.boolean(),
  status: SessionStatus,
  seats: z.array(SeatView),
  ply: z.int(),
  num_plies: z.int(),
  to_move: ToMove,
  legal_actions: z.array(Action).nullable(),
  chance_outcomes: z.array(ChanceOutcome).nullable(),
  history: z.array(HistoryEntry),
  rewards: z.array(z.number()).nullable(),
  returns: z.array(z.number()).nullable(),
  state_text: z.string().nullable(),
  observation_text: z.string().nullable(),
  information_state_text: z.string().nullable(),
  struct: JsonValue,
  observation_struct: JsonValue,
  presentation: Presentation.nullable(),
});
export type Frame = z.infer<typeof Frame>;

/**
 * Gives a player chips from the treasury.
 *
 * Attributes:
 *   email: The player's email.
 *   amount: The chips to give, at least 1.
 */
export const Grant = z.object({
  email: z.string(),
  amount: z.int(),
});
export type Grant = z.infer<typeof Grant>;

/**
 * The server's identity and capabilities.
 *
 * Attributes:
 *   version: The installed Doggybank server package's version.
 *   revision: The source revision the server runs from, or null when unknown.
 *   capabilities: What the server can do.
 */
export const Health = z.object({
  version: z.string(),
  revision: z.string().nullable(),
  capabilities: Capabilities,
});
export type Health = z.infer<typeof Health>;

/**
 * The signed-in player's account.
 *
 * Attributes:
 *   name: The name they chose at sign-up; null for an account without one.
 *   balance: The chips they hold off the tables.
 *   kind: person, internal or test, from their listing; null for none.
 *   seats: Every table they sit at, the earliest first, so a player who
 *     closed the tab finds their chips.
 *   dogfood_winnings: The dogfood chips they have won over every finished
 *     hand of every dogfood room, net of their losses.
 */
export const Me = z.object({
  name: z.string().nullable(),
  balance: z.int(),
  kind: z.string().nullable(),
  seats: z.array(TableSeat),
  dogfood_winnings: z.int(),
});
export type Me = z.infer<typeof Me>;

export const MoveKind = z.enum(['fold', 'check', 'call', 'bet', 'raise']);
export type MoveKind = z.infer<typeof MoveKind>;

/**
 * A kind of legal move.
 *
 * Attributes:
 *   kind: fold, check, call, bet or raise.
 *   min: For a call, bet or raise, the least amount it allows; null for a
 *     fold or a check. A bet or raise amount is the total the seat's bet
 *     rises to, and a call's is the chips it adds.
 *   max: The most it allows, as `min`.
 */
export const Move = z.object({
  kind: MoveKind,
  min: z.int().nullable(),
  max: z.int().nullable(),
});
export type Move = z.infer<typeof Move>;

/**
 * The odds once a street's board was dealt.
 *
 * Attributes:
 *   board: The board on that street, written like `7h4d8s`.
 *   equities: Each seat's share of the pot, in seat order; null for a seat
 *     whose hand the viewer cannot see.
 */
export const StreetOdds = z.object({
  board: z.string(),
  equities: z.array(z.number().nullable()),
});
export type StreetOdds = z.infer<typeof StreetOdds>;

/**
 * Every street dealt so far, for the hands the viewer can see; none when it sees none.
 *
 * Attributes:
 *   streets: One entry per street dealt, preflop first.
 */
export const Odds = z.object({
  streets: z.array(StreetOdds),
});
export type Odds = z.infer<typeof Odds>;

/**
 * Plays a move by what it does, as a person or an LLM names it.
 *
 * Attributes:
 *   kind: fold, check, call, bet or raise.
 *   amount: For a bet or a raise, the total the seat's bet rises to, as the
 *     seat's observation lists it. Null for the other kinds.
 */
export const PlayMove = z.object({
  kind: MoveKind,
  amount: z.int().nullable().exactOptional(),
});
export type PlayMove = z.infer<typeof PlayMove>;

/**
 * Restarts the live game, keeping the session's seats.
 *
 * Attributes:
 *   history: Actions to replay from the initial state, chance outcomes
 *     included, as in a frame's `history`; null or empty for a fresh game.
 */
export const Reset = z.object({
  history: z.array(z.int()).nullable(),
});
export type Reset = z.infer<typeof Reset>;

/**
 * A room, as the player asking sees it.
 *
 * Attributes:
 *   code: The code players join it with.
 *   buy_in: The chips a seat costs; null for a room played for nothing.
 *   session_id: The id of its latest hand; null once it has closed.
 *   seat: The seat the player holds in the latest hand; null when they sit it out.
 *   stack: The player's chips at the table; null when they do not sit there.
 *   stacks: Every stack at the table, in the order the players sat.
 *   dogfood_of: The room this dogfood room replays, for dogfood chips that
 *     no account holds; null for a room played for chips or for nothing.
 *   allows_dogfood: Whether the player lets others at this room seat them
 *     in its dogfood rooms.
 */
export const RoomView = z.object({
  code: z.string(),
  buy_in: z.int().nullable(),
  session_id: z.string().nullable(),
  seat: z.int().nullable(),
  stack: z.int().nullable(),
  stacks: z.array(z.int()),
  dogfood_of: z.string().nullable(),
  allows_dogfood: z.boolean(),
});
export type RoomView = z.infer<typeof RoomView>;

/**
 * The answer to closing a session: the server has forgotten it.
 *
 * Attributes:
 *   id: The id of the session closed.
 */
export const SessionClosed = z.object({
  id: z.string(),
});
export type SessionClosed = z.infer<typeof SessionClosed>;

/**
 * Sets a player's chips to an exact amount, moving the difference to or from the treasury.
 *
 * Attributes:
 *   email: The player's email.
 *   balance: The chips the player holds after, at least 0.
 */
export const SetBalance = z.object({
  email: z.string(),
  balance: z.int(),
});
export type SetBalance = z.infer<typeof SetBalance>;

/**
 * A seat's turn, in the few fields a decision is made from.
 *
 * Attributes:
 *   seat: The seat whose turn it is to read.
 *   to_move: Whether the seat is to act now.
 *   finished: Whether the hand is over.
 *   street: 0 preflop, then 1 to 3 for the flop, turn and river; null once over.
 *   hole: The seat's two cards, written like `As`.
 *   board: The cards on the board.
 *   pot: Every chip bet this hand, the current bets included.
 *   to_call: The chips the seat adds to call.
 *   stacks: Each seat's chips behind, not yet bet.
 *   bets: Each seat's bet on this street.
 *   moves: The seat's legal moves; empty unless it is to act.
 */
export const Turn = z.object({
  seat: z.int(),
  to_move: z.boolean(),
  finished: z.boolean(),
  street: z.int().nullable(),
  hole: z.array(z.string()),
  board: z.array(z.string()),
  pot: z.int(),
  to_call: z.int(),
  stacks: z.array(z.int()),
  bets: z.array(z.int()),
  moves: z.array(Move),
});
export type Turn = z.infer<typeof Turn>;

/**
 * Every response body the server sends.
 */
export const ResponseBody = z.union([
  Frame,
  Catalogue,
  Health,
  SessionClosed,
  Error,
  Me,
  Accounts,
  RoomView,
  DogfoodPanel,
  Turn,
  Odds,
]);
export type ResponseBody = z.infer<typeof ResponseBody>;
