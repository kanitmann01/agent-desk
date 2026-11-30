// The settings surface's words (036-1), mirrored from the server kit
// (src/nexuusbot/server/settings_kit.py) so a row reads the same in
// both clients: labels, the one-sentence hint of each toggle, the
// choice cycles, and the value words. The settings document carries the
// values; this module carries only the words.

export const TOGGLE_LABELS: Record<string, string> = {
  excel_enabled: 'Sales workbook watching',
  calendar_enabled: 'Calendar reading',
  endpoint_enabled: 'AI calls (assistant and research)',
  quiet_hours: 'Quiet hours (18:00-08:00)',
  daily_cap: 'Notifications per day',
  mail_enabled: 'Mail digest (headers only)',
  mail_feeder: 'Fetch Outlook alerts',
  calendar_feeder: 'Read Outlook reminders',
  sample_data: 'Sample data',
  semantic_memory: 'Semantic memory (embeddings)',
  suggest_headers_only: 'Suggest columns from headers only',
  plugin_instance_cap: 'Plugin instances per plugin',
  recommendations: 'Recommendations',
  recommend_deadlines: 'Deadline recommendations',
  recommend_meetings: 'Meeting prep recommendations',
  recommend_horizon_days: 'Look ahead',
  recommend_model_rank: 'Rank with my AI',
  recommend_threshold: 'Rank at or above',
  autonomy: 'Act on its own',
  agent_loop_minutes: 'Check every',
  auto_update: 'Install updates',
  auto_update_plugins: 'Update plugins too',
  learn_topics: 'Learn focus topics from repeated asks',
  learn_profile: 'Learn lines about you from your recent asks',
  memory_capture: 'Learn facts as you work',
  memory_auto_approve: 'Learn automatically',
  memory_capture_assistant: 'Learn from Assistant conversations',
  memory_capture_research: 'Learn from Research questions',
  memory_capture_workbook: 'Learn from the sales workbook',
  memory_capture_agents: 'Learn from the runs on the agents page',
  skills_auto_create: 'Skills: create from repeated asks',
  skills_auto_refine: 'Skills: improve from feedback',
  skills_curator: 'Skills: weekly curator',
  plugins_auto_create: 'Plugins: create from repeated asks',
};

export const HINTS: Record<string, string> = {
  excel_enabled: 'Reads the sales workbook so tiles show current numbers.',
  calendar_enabled: 'Reads your calendar so meetings and deadlines reach the desk.',
  endpoint_enabled: 'Turns the calls to your AI on or off, for the assistant and for research.',
  quiet_hours: 'Holds notifications back between 18:00 and 08:00.',
  daily_cap: 'Caps the notifications of one day: three, one, or inbox only.',
  mail_enabled: 'Builds the mail digest from the headers of your exported mail files.',
  mail_feeder: 'Reads Outlook alerts from the notification store on this computer into the mail folder.',
  calendar_feeder: 'Reads Outlook reminders from the OS notification store into a calendar file.',
  sample_data: 'Fills a fresh desk with labelled example content, all tagged Sample; off removes exactly what it added.',
  semantic_memory: 'Finds facts by meaning as well as by their words.',
  suggest_headers_only: 'Suggestions see only your column names; off, up to five rows go too.',
  plugin_instance_cap: 'Caps how many copies of one plugin the desk can install.',
  recommendations: 'Turns suggestion cards on or off as a whole; off stops new ones and keeps the old.',
  recommend_deadlines: 'Turns a deadline saved in memory into a waiting card in Decisions.',
  recommend_meetings: 'Turns an upcoming meeting into a meeting prep card.',
  recommend_horizon_days: 'Sets how far ahead a saved deadline becomes a card.',
  recommend_model_rank: 'Asks your AI for a short reason and keeps only cards at or above the chosen score.',
  recommend_threshold: 'The score a card needs before it is shown; lower scores rest until the next morning.',
  autonomy: 'The desk acts on its own, and every change it makes is recorded on the Activity page with an Undo.',
  agent_loop_minutes: 'Sets how often the desk runs its own pass; off stops the automatic checks.',
  auto_update: 'Installs a newer version of the desk by itself when IT publishes one; off, it only tells you one exists.',
  auto_update_plugins: 'Includes your installed plugins when an update runs.',
  learn_topics: 'Learns your focus topics from asks you repeat.',
  learn_profile: 'Learns short lines about you from your recent asks; it needs your AI on too.',
  memory_capture: 'Lets the desk learn facts as you work.',
  memory_auto_approve: 'Saves a fact as soon as the desk notices it; off, it waits for you in the inbox.',
  memory_capture_assistant: 'Learns facts from what you tell the Assistant.',
  memory_capture_research: 'Learns facts from what you ask in Research.',
  memory_capture_workbook: 'Learns facts from the sales workbook you connected.',
  memory_capture_agents: 'Learns facts from the runs on the agents page.',
  skills_auto_create: 'Turns an ask you repeat into a saved skill, by itself.',
  skills_auto_refine: 'Improves desk-made skills from the feedback you queue.',
  skills_curator: 'Moves unused, unpinned desk-made skills toward archived once a week.',
  plugins_auto_create: 'Builds and installs a plugin from a repeated tile ask; every install lands in the ledger with an undo.',
};

/** The choice keys cycle in this order, the store's own (settings.py CHOICES). */
export const CHOICES: Record<string, number[]> = {
  daily_cap: [3, 1, 0],
  plugin_instance_cap: [6, 5, 4, 3, 2, 1],
  recommend_horizon_days: [14, 7, 30],
  recommend_threshold: [7, 5, 9],
  agent_loop_minutes: [60, 30, 240, 0],
};

/** True for the keys whose rows cycle named values. */
export const isChoiceKey = (key: string): boolean => key in CHOICES;

/** The interval words of the Check every row. */
const INTERVAL_WORDS: Record<number, string> = {
  60: '1 hour', 30: '30 min', 240: '4 hours', 0: 'Off',
};

/** The value's plain words, exactly what the server kit's toggle_row shows. */
export function valueWord(key: string, value: boolean | number): string {
  if (key === 'daily_cap') {
    return ({ 3: '3 (normal)', 1: '1 (quiet)', 0: '0 (inbox only)' })[value as number] ?? String(value);
  }
  if (key === 'agent_loop_minutes') {
    return INTERVAL_WORDS[value as number] ?? String(value);
  }
  if (key === 'plugin_instance_cap') return String(value);
  if (key === 'recommend_horizon_days') return `${value} days`;
  if (key === 'recommend_threshold') return `${value} or higher`;
  return value ? 'On' : 'Off';
}

/** The next value a toggle click asks for: flip a boolean, cycle a choice. */
export function nextValue(key: string, value: boolean | number): boolean | number {
  if (isChoiceKey(key)) {
    const options = CHOICES[key];
    const at = options.indexOf(value as number);
    return options[(at + 1) % options.length];
  }
  return !value;
}

// The activity trail's kind vocabulary (audit_view.py KINDS): the action
// prefix families and the plain word each renders as. Order is stable;
// the summary line and the filter chips follow it.
export const KINDS: ReadonlyArray<readonly [string, string]> = [
  ['inbox.', 'Decision'],
  ['demo.', 'Decision'],
  ['ledger.', 'Decision'],
  ['keys.', 'Decision'],
  ['memory.', 'Memory'],
  ['profile.', 'Memory'],
  ['llm.', 'Model call'],
  ['excel.', 'File'],
  ['calendar.', 'File'],
  ['mail.', 'Mail'],
  ['plugin.', 'Plugin'],
  ['registry.', 'Registry'],
  ['settings.', 'Settings'],
  ['peer.', 'Peer'],
  ['deskcheck.', 'Desk check'],
  ['agentloop.', 'Agent'],
  ['recommend.', 'Agent'],
  ['update.', 'Update'],
  ['skill.', 'Skills'],
];

/** The trail's word for an action, from its family prefix. */
export function kindFor(action: string): string {
  for (const [prefix, label] of KINDS) {
    if (action.startsWith(prefix)) return label;
  }
  return 'Other';
}

/** A decision's plain word, or the action code for everything else. */
const DECISIONS: Record<string, string> = {
  'inbox.approved': 'accepted',
  'inbox.denied': 'dismissed',
  'inbox.edited': 'edited',
  'inbox.snoozed': 'snoozed',
  'inbox.more-info': 'more-info',
  'inbox.pending': 'pending',
  'inbox.restored': 'restored',
  'inbox.cleared': 'cleared',
  'demo.seeded': 'sample on',
  'demo.cleared': 'sample off',
};

/** A decision's plain word, or the action code for everything else. */
export const wordFor = (action: string): string => DECISIONS[action] ?? action;

/** A stored timestamp as local wall-clock time, to the second. */
export function whenText(ts: number): string {
  const at = new Date(ts * 1000);
/** One zero-padded clock component. */
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`
    + ` ${pad(at.getHours())}:${pad(at.getMinutes())}:${pad(at.getSeconds())}`;
}

/** An epoch stamp as the page's local wall-clock time, to the minute. */
export function clockText(ts: number): string {
  const at = new Date(ts * 1000);
/** One zero-padded clock component. */
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`
    + ` ${pad(at.getHours())}:${pad(at.getMinutes())}`;
}
