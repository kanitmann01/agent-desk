// The presentation deck form in the SPA (037-14): the same picker the
// server page draws, against the same run endpoint. Every field the
// server's form posts rides the JSON body under its own name, so the
// endpoint needs no second contract.
import { useId, useState, type FormEvent } from 'react';
import { postJson } from '../api';
import Button from '../components/Button';
import Notice from '../components/Notice';
import { refusalText } from './outcome';
import type {
  AgentRunResult, DeckFormState, PackRow, RosterAgent,
} from './types';

interface PresentationFormProps {
  packs: PackRow[];
  endpointReady: boolean;
  endpointSentence: string;
  researchReady: boolean;
  researchSentence: string;
  deck: DeckFormState;
  onRan: (run: AgentRunResult, agent: RosterAgent) => void;
}

const PRESENTATION: RosterAgent = {
  id: 'presentation',
  name: 'Presentation',
  blurb: 'A deck from a template you pick.',
};

/** The recipe a pack starts on, with the remembered pick when it still exists. */
function initialRecipes(packs: PackRow[], deck: DeckFormState): Record<string, string> {
  const recipes: Record<string, string> = {};
  for (const pack of packs) {
    recipes[pack.id] = pack.recipes[0] ?? '';
  }
  const chosen = packs.find((pack) => pack.id === deck.template);
  if (chosen && deck.recipe && chosen.recipes.includes(deck.recipe)) {
    recipes[chosen.id] = deck.recipe;
  }
  return recipes;
}

/** The deck form: topic, template, variant, sources, research and ideas. */
export default function PresentationForm({
  packs, endpointReady, endpointSentence, researchReady, researchSentence,
  deck, onRan,
}: PresentationFormProps) {
  const [topic, setTopic] = useState(deck.topic);
  const [ideas, setIdeas] = useState(deck.ideas);
  const [template, setTemplate] = useState(deck.template || packs[0]?.id || '');
  const [variant, setVariant] = useState(deck.variant);
  const [recipes, setRecipes] = useState(() => initialRecipes(packs, deck));
  const [memory, setMemory] = useState(true);
  const [workbook, setWorkbook] = useState(true);
  const [watch, setWatch] = useState(true);
  const [research, setResearch] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const briefId = `brief-presentation-${useId()}`;
  const ideasId = `ideas-presentation-${useId()}`;

  const chosen = packs.find((pack) => pack.id === template);
  const variants = packs.flatMap((pack) => pack.variants)
    .filter((name, index, all) => all.indexOf(name) === index);
  const chosenVariant = chosen?.variants.includes(variant)
    ? variant : (chosen?.variants[0] ?? variants[0] ?? '');
  const disabled = !endpointReady;

  /** Post the deck brief; a refusal keeps every typed field. */
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || disabled) return;
    setError('');
    setPending(true);
    try {
      const result = await postJson('/agents/run', {
        agent: 'presentation',
        brief: topic,
        ideas,
        template,
        variant: chosenVariant,
        recipe: recipes[template] ?? '',
        [`recipe-${template}`]: recipes[template] ?? '',
        use_memory: memory ? 1 : 0,
        use_workbook: workbook ? 1 : 0,
        use_watch: watch ? 1 : 0,
        use_research: research ? 1 : 0,
      });
      if (!result.ok) {
        setError(refusalText(result.data, 'The deck was refused. Your brief is still here.'));
        return;
      }
      setTopic('');
      setIdeas('');
      onRan(result.data as AgentRunResult, PRESENTATION);
    } catch {
      setError('The desk could not be reached just now. Your brief is still here; try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <article className="card agents-card" id="agent-presentation">
      <h3>Presentation</h3>
      <p>A deck from a template you pick. The topic is one short brief.</p>
      {endpointSentence ? <p className="empty">{endpointSentence}</p> : null}
      <form className="cardform presentation-form" onSubmit={(event) => void submit(event)}
        aria-busy={pending || undefined}>
        <label className="empty" htmlFor={briefId}>Topic</label>
        <textarea id={briefId} name="brief" rows={2} required disabled={disabled}
          value={topic} onChange={(event) => setTopic(event.target.value)}
          placeholder="e.g. the Q3 business review" />
        <Button type="submit" tone="primary" pending={pending}
          pendingLabel="Building..." disabled={disabled} failed={error}>
          Run Presentation
        </Button>
        <fieldset className="template-tiles" disabled={disabled}>
          <legend className="empty">Template</legend>
          {packs.map((pack) => (
            <label className="template-tile" key={pack.id}>
              <input type="radio" name="template" value={pack.id} aria-label={pack.name}
                checked={template === pack.id} disabled={disabled}
                onChange={() => setTemplate(pack.id)} />
              <span className="thumbs">
                {pack.variants.map((name) => (
                  <img key={name} src={`/agents/templates/${pack.id}/${name}.png`}
                    alt={`${pack.name}, ${name}`} width={320} height={180} />
                ))}
              </span>
              <b>{pack.name}</b>
              <select name={`recipe-${pack.id}`} aria-label={`Slide outline for ${pack.name}`}
                value={recipes[pack.id] ?? ''} disabled={disabled}
                onChange={(event) => setRecipes({
                  ...recipes, [pack.id]: event.target.value,
                })}>
                {pack.recipes.map((recipe) => (
                  <option key={recipe} value={recipe}>
                    {pack.recipeLabels[recipe] ?? recipe}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </fieldset>
        <fieldset className="variant-row" disabled={disabled}>
          <legend className="empty">Variant</legend>
          {variants.map((name) => (
            <label key={name}>
              <input type="radio" name="variant" value={name}
                checked={name === chosenVariant} disabled={disabled}
                onChange={() => setVariant(name)} /> {name.charAt(0).toUpperCase() + name.slice(1)}
            </label>
          ))}
        </fieldset>
        <fieldset className="source-row">
          <legend className="empty">Use</legend>
          <label>
            <input type="checkbox" name="use_memory" checked={memory} disabled={disabled}
              onChange={(event) => setMemory(event.target.checked)} /> Memory
          </label>
          <label>
            <input type="checkbox" name="use_workbook" checked={workbook} disabled={disabled}
              onChange={(event) => setWorkbook(event.target.checked)} /> Workbook tracker
          </label>
          <label>
            <input type="checkbox" name="use_watch" checked={watch} disabled={disabled}
              onChange={(event) => setWatch(event.target.checked)} /> Page watch
          </label>
        </fieldset>
        {researchReady ? (
          <label>
            <input type="checkbox" name="use_research" checked={research}
              onChange={(event) => setResearch(event.target.checked)} /> Web research
          </label>
        ) : (
          <>
            <p className="empty">{researchSentence}</p>
            <label>
              <input type="checkbox" name="use_research" disabled /> Web research
            </label>
          </>
        )}
        <details className="deck-tools">
          <summary>Give the agent more direction (optional)</summary>
          <label className="empty" htmlFor={ideasId}>Ideas</label>
          <textarea id={ideasId} name="ideas" rows={4} disabled={disabled}
            value={ideas} onChange={(event) => setIdeas(event.target.value)}
            placeholder="e.g. keep it to five slides, end with the hiring ask, audience is the board" />
        </details>
        <Notice kind="alert" text={error} />
      </form>
      <details className="deck-tools">
        <summary>Deck tools (for agents and scripts)</summary>
        <p className="empty">These run without a model endpoint. Create, inspect and render
          return a file and a download address; outline returns text.</p>
        <ul>
          <li><code>presentation_outline</code> turns a one-line brief into slide text.</li>
          <li><code>presentation_create</code> writes a valid .pptx from that outline.</li>
          <li><code>presentation_inspect</code> reads a deck back as text and package checks.</li>
          <li><code>presentation_render</code> makes a PDF and slide images when PowerPoint
            or LibreOffice is installed.</li>
        </ul>
        <p className="empty">HTTP: <code>POST /api/presentation/tools</code> with
          {' '}<code>{'{"tool": "presentation_create", "brief": "the Q3 review"}'}</code>.
          Live schemas at <code>GET /api/presentation/tools</code>.</p>
        <p className="empty">CLI: <code>python -m nexuusbot.presentations.cli create
          --brief &quot;the Q3 review&quot; --out deck.pptx</code></p>
      </details>
    </article>
  );
}
