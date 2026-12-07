// The Agents surface's one read document (037-12): the roster, the recent
// runs, the presentation picker's packs and form memory, and both readiness
// flags with their sentences. The shapes mirror the server's JSON exactly;
// the page renders from them and never re-derives a field.

/** One roster entry: the id the run endpoint takes, its name and blurb. */
export interface RosterAgent {
  id: string;
  name: string;
  blurb: string;
}

/** One recorded run, newest first in the document. */
export interface AgentRun {
  id: number;
  agentId: string;
  brief: string;
  status: string;
  cause: string;
  reply: string;
  artifact: Record<string, unknown> | null;
  facts: Array<Record<string, unknown>>;
  feedback: string;
  feedbackTs: number | null;
  createdTs: number;
}

/** One presentation pack as the picker reads it. */
export interface PackRow {
  id: string;
  name: string;
  variants: string[];
  thumbs: string[];
  recipes: string[];
  recipeLabels: Record<string, string>;
}

/** The deck form's memory: the newest run's pick plus any typed words. */
export interface DeckFormState {
  topic: string;
  ideas: string;
  template: string;
  recipe: string;
  variant: string;
}

/** GET /agents as one document. */
export interface AgentsDocument {
  version: string;
  roster: RosterAgent[];
  runs: AgentRun[];
  historyAvailable: boolean;
  live: boolean;
  packs: PackRow[];
  endpointReady: boolean;
  endpointSentence: string;
  researchReady: boolean;
  researchSentence: string;
  deck: DeckFormState;
  notice: string;
  noticeKind: string;
  typedAgent: string;
  typedBrief: string;
  typedIdeas: string;
}

/** POST /agents/run's success answer: the recorded run, shaped for a client. */
export interface AgentRunResult {
  id: number;
  agent: string;
  status: string;
  cause: string;
  reply: string;
  artifact: unknown;
  facts: unknown[];
}

/** A run still in flight: a worker row or a deck being built. */
export function isLiveStatus(status: string): boolean {
  return status === 'running' || status === 'building';
}
