// The ledger's undo answer, as every ask-first confirm and result carries
// it. The sentence comes from the server so the confirm and the result
// cannot disagree, and a window is present only when one really exists.
export interface UndoAnswer {
  canUndo: boolean;
  sentence: string;
  windowS?: number | null;
  expiresTs?: number | null;
}
