import { ReactNode } from "react";
import { Card, Field, Flags, Lang, QType, TYPES } from "./api";

export type SayField = "number" | "marks" | "question" | "options" | "answer";
interface Props { card: Card; flags: Flags; lang: Lang; recording: string | null; busy: boolean; onChange: (c: Card, touched: Field[]) => void; onSay: (f: SayField) => void }
const LETTERS = "ABCDEF";
const relabel = (o: Card["options"]) => o.map((x, i) => ({ ...x, label: LETTERS[i] }));
const NAMES: Record<SayField, string> = { number: "question number", marks: "marks", question: "question", options: "options", answer: "answer" };

export function Review({ card, flags, lang, recording, busy, onChange, onSay }: Props) {
  const set = (patch: Partial<Card>) => onChange({ ...card, ...patch }, Object.keys(patch) as Field[]);
  const say = (f: SayField) => (
    <button type="button" className={"say" + (recording === f ? " on" : "")} disabled={busy || (!!recording && recording !== f)} onClick={() => onSay(f)}
      aria-label={recording === f ? `Stop recording the ${NAMES[f]}` : `Say the ${NAMES[f]} again`}>{recording === f ? "Stop" : "Say again"}</button>
  );
  const box = (f: Field, label: string, control: ReactNode, sayable?: SayField) => (
    <div className={"field f-" + f + (flags[f] ? " check" : "")}>
      <div className="top"><label htmlFor={"f-" + f}>{label}</label>{sayable && say(sayable)}</div>
      {control}
      {flags[f] && <p className="why">{flags[f]}</p>}
    </div>
  );
  const int = (v: string) => (v === "" ? null : Math.max(1, Math.trunc(Number(v))));

  function changeType(type: QType | null) {
    const patch: Partial<Card> = { type };
    if (type !== "mcq") patch.options = [];
    else if (!card.options.length) patch.options = relabel([{ label: "", text: "" }, { label: "", text: "" }]);
    if (type !== "match") patch.pairs = [];
    else if (!card.pairs.length) patch.pairs = [{ left: "", right: "" }, { left: "", right: "" }];
    if (type === "mcq" || type === "true_false" || card.type === "mcq" || card.type === "true_false") patch.answer = null;
    set(patch);
  }
  function dropOption(i: number) {
    const at = LETTERS.indexOf(card.answer ?? "-");
    set({ options: relabel(card.options.filter((_, j) => j !== i)), answer: at < 0 || at === i ? null : LETTERS[at > i ? at - 1 : at] });
  }

  return (
    <div className="review">
      <div className="trio">
        {box("number", "No.", <input id="f-number" type="number" min={1} value={card.number ?? ""} onChange={(e) => set({ number: int(e.target.value) })} />, "number")}
        {box("marks", "Marks", <input id="f-marks" type="number" min={1} max={100} value={card.marks ?? ""} onChange={(e) => set({ marks: int(e.target.value) })} />, "marks")}
        {box("type", "Type", <select id="f-type" value={card.type ?? ""} onChange={(e) => changeType((e.target.value || null) as QType | null)}>
          <option value="">Choose a type</option>{Object.entries(TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>)}
      </div>
      {box("question", "Question", <textarea id="f-question" lang={lang} rows={3} value={card.question} onChange={(e) => set({ question: e.target.value })} />, "question")}
      {card.type === "mcq" && box("options", "Options. Tap a letter to mark the right answer.", <div className="choices" id="f-options">
        {card.options.map((o, i) => (
          <div key={i}>
            <button type="button" className="letter" aria-pressed={card.answer === o.label} aria-label={`${o.label} is the right answer`} onClick={() => set({ answer: card.answer === o.label ? null : o.label })}>{o.label}</button>
            <input lang={lang} value={o.text} aria-label={`Option ${o.label}`} onChange={(e) => set({ options: card.options.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)) })} />
            <button type="button" className="link" aria-label={`Remove option ${o.label}`} onClick={() => dropOption(i)}>Remove</button>
          </div>
        ))}
        {card.options.length < 6 && <button type="button" className="link" onClick={() => set({ options: relabel([...card.options, { label: "", text: "" }]) })}>Add an option</button>}
      </div>, "options")}
      {card.type === "match" && box("pairs", "Pairs", <div className="choices" id="f-pairs">
        {card.pairs.map((p, i) => (
          <div key={i}>
            {(["left", "right"] as const).map((k) => <input key={k} lang={lang} value={p[k]} aria-label={`Pair ${i + 1}, ${k}`} onChange={(e) => set({ pairs: card.pairs.map((x, j) => (j === i ? { ...x, [k]: e.target.value } : x)) })} />)}
            <button type="button" className="link" aria-label={`Remove pair ${i + 1}`} onClick={() => set({ pairs: card.pairs.filter((_, j) => j !== i) })}>Remove</button>
          </div>
        ))}
        <button type="button" className="link" onClick={() => set({ pairs: [...card.pairs, { left: "", right: "" }] })}>Add a pair</button>
      </div>)}
      {card.type === "true_false" ? box("answer", "Answer", <div className="tf" id="f-answer">{["True", "False"].map((v) => <button type="button" key={v} aria-pressed={card.answer === v} onClick={() => set({ answer: card.answer === v ? null : v })}>{v}</button>)}</div>, "answer")
        : card.type === "mcq" ? box("answer", card.answer ? `Right answer: ${card.answer}` : "No right answer marked", null, "answer")
        : box("answer", "Answer", <input id="f-answer" lang={lang} value={card.answer ?? ""} onChange={(e) => set({ answer: e.target.value || null })} />, "answer")}
    </div>
  );
}
