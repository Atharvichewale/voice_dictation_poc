import { useEffect, useRef, useState } from "react";
import { Card, Draft, EMPTY, Field, Flags, LANGS, Paper, Question, TYPES, api } from "./api";
import { PaperForm } from "./Papers";
import { Review, SayField } from "./Review";
import { Sheet } from "./Sheet";
import { useRecorder } from "./useRecorder";

const EXAMPLE = {
  en: "“Question 3, two marks, what is photosynthesis? Option A making food, option B breathing. Correct answer is option A.”",
  hi: "“प्रश्न तीन, दो अंक, प्रकाश संश्लेषण क्या है? विकल्प ए भोजन बनाना, विकल्प बी सांस लेना। सही उत्तर विकल्प ए।”",
  mr: "“प्रश्न तीन, दोन गुण, प्रकाश संश्लेषण म्हणजे काय? पर्याय अ अन्न तयार करणे, पर्याय ब श्वास घेणे. योग्य उत्तर पर्याय अ.”",
};
/** The question on the desk. `ai` is what was proposed, kept to count corrections. */
interface Open { card: Card; ai: Card | null; flags: Flags; transcript: string; startedAt: number | null; editing: string | null }

export function Workspace({ id }: { id: string }) {
  const [paper, setPaper] = useState<Paper>(), [open, setOpen] = useState<Open | null>(null);
  const [busy, setBusy] = useState(""), [error, setError] = useState(""), [done, setDone] = useState(""), [settings, setSettings] = useState(false);
  const review = useRef<HTMLElement>(null);
  const base = `/papers/${id}`;
  useEffect(() => { api<Paper>(base).then(setPaper, (e) => setError(e.message)); }, [base]);
  useEffect(() => {
    if (!open) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [open]);

  async function run(label: string, work: () => Promise<void>) {
    setBusy(label); setError(""); setDone("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  }
  const show = (d: Draft, startedAt: number | null) => {
    setOpen({ card: d.card, ai: d.card, flags: d.flags, transcript: d.transcript, startedAt, editing: null });
    setTimeout(() => review.current?.scrollIntoView({ block: "nearest" }));
  };

  const rec = useRecorder<"whole" | SayField>((clip, target, startedAt) => {
    const f = new FormData();
    f.append("audio", clip, "clip");
    if (target === "whole") void run("Writing down what you said…", async () => show(await api<Draft>(`${base}/dictate`, "POST", f), startedAt));
    else void run("Writing down what you said…", async () => {
      f.append("field", target);
      if (open?.card.type) f.append("kind", open.card.type);
      const { value } = await api<{ value: never }>(`${base}/dictate-field`, "POST", f);
      setOpen((o) => o && change(o, { ...o.card, [target]: value, ...(target === "options" ? { type: "mcq" as const, answer: null } : {}) }, target === "options" ? ["options", "type"] : [target]));
    });
  }, setError);

  function change(o: Open, card: Card, touched: Field[]): Open {
    const flags = { ...o.flags };
    touched.forEach((t) => delete flags[t]);
    return { ...o, card, flags };
  }
  const save = () => open && run("Saving…", async () => {
    const card = { ...open.card, question: open.card.question.trim(), options: open.card.options.map((x) => ({ ...x, text: x.text.trim() })), pairs: open.card.pairs.filter((p) => p.left.trim() && p.right.trim()) };
    setPaper(open.editing ? await api<Paper>(`${base}/questions/${open.editing}`, "PUT", card)
      : await api<Paper>(`${base}/questions`, "POST", { card, draft: open.ai, transcript: open.transcript, seconds: open.startedAt ? (Date.now() - open.startedAt) / 1000 : null }));
    setOpen(null);
    setDone(open.editing ? "Changes saved." : `Question ${card.number ?? ""} approved. Dictate the next one.`.replace("  ", " "));
  });
  const remove = (q: Question) => { if (confirm("Delete this question from the paper?")) void run("Deleting…", async () => setPaper(await api<Paper>(`${base}/questions/${q.id}`, "DELETE"))); };

  if (!paper) return <main className="page">{error && <p className="error" role="alert">{error} <a href="#/">Back to your papers</a></p>}</main>;
  const whole = rec.target === "whole", clock = `${Math.floor(rec.seconds / 60)}:${String(Math.floor(rec.seconds % 60)).padStart(2, "0")}`;

  return (
    <main className="work">
      <div className="desk">
        <section className="mic" aria-label="Dictate">
          <button className={"record" + (whole ? " on" : "")} style={{ "--level": whole ? rec.level : 0 } as React.CSSProperties} disabled={!!busy || (!!rec.target && !whole) || !!open?.editing}
            onClick={() => (whole ? rec.stop() : (!open || confirm("Replace the question you are reviewing? It has not been approved.")) && rec.start("whole"))}>
            <svg viewBox="0 0 24 24" aria-hidden="true">{whole ? <rect x="6" y="6" width="12" height="12" rx="1" /> : <><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></>}</svg>
            <span className="sr">{whole ? "Stop and draft the question" : "Dictate a question"}</span>
          </button>
          <div aria-live="polite">
            <strong>{busy || (whole ? `Listening ${clock}. Tap to finish.` : open ? (open.editing ? "Editing an approved question" : "Check it, then approve") : "Tap and say one question")}</strong>
            {whole ? <button className="link" onClick={() => rec.stop(false)}>Discard this recording</button>
              : !open && !busy && <p lang={paper.language}>{EXAMPLE[paper.language]}</p>}
          </div>
        </section>
        {error && <p className="error" role="alert">{error}</p>}
        {done && <p className="note" role="status">{done}</p>}
        {!open && !rec.target && !busy && <button className="link" onClick={() => { setDone(""); setError(""); setOpen({ card: EMPTY, ai: null, flags: {}, transcript: "", startedAt: null, editing: null }); }}>Type a question instead</button>}
        {open && (
          <section ref={review} aria-label="Review the question">
            {open.ai && <details><summary>What was heard</summary>
              <textarea lang={paper.language} rows={3} aria-label="What was heard" value={open.transcript} onChange={(e) => setOpen({ ...open, transcript: e.target.value })} />
              <button disabled={!!busy || !open.transcript.trim()} onClick={() => run("Drafting again…", async () => show(await api<Draft>(`${base}/draft`, "POST", { text: open.transcript }), open.startedAt))}>Draft again from this text</button>
            </details>}
            <Review card={open.card} flags={open.flags} lang={paper.language} busy={!!busy} recording={rec.target}
              onChange={(c, t) => setOpen((o) => o && change(o, c, t))} onSay={(f) => (rec.target === f ? rec.stop() : rec.start(f))} />
            <div className="actions">
              <button className="primary" disabled={!!busy || !!rec.target} onClick={save}>{open.editing ? "Save changes" : "Approve question"}</button>
              <button disabled={!!busy || !!rec.target} onClick={() => { setOpen(null); setError(""); }}>{open.editing ? "Cancel" : "Discard"}</button>
            </div>
          </section>
        )}
      </div>

      <div className="side">
        {settings ? <PaperForm initial={paper} action="Save settings" onCancel={() => setSettings(false)} onSave={async (p) => { setPaper(await api<Paper>(base, "PUT", p)); setSettings(false); }} /> : (
          <div className="summary">
            <p><strong>{paper.checks.marks} of {paper.total_marks} marks</strong> in {LANGS[paper.language]}</p>
            {paper.checks.mix.length > 0 && <ul className="plain">{paper.checks.mix.map((m) => <li key={m.type} className={m.want && m.have === m.want ? "ok" : ""}>{TYPES[m.type]}: {m.have}{m.want ? ` of ${m.want}` : ""}</li>)}</ul>}
            {paper.checks.warnings.map((w) => <p key={w} className="why">{w}</p>)}
            <div className="actions">
              {paper.count > 0 && <><a className="button" href={`/api${base}/export.csv`} download>Export for CMS (CSV)</a><button onClick={() => print()}>Print</button></>}
              <button onClick={() => setSettings(true)}>Paper settings</button>
            </div>
          </div>
        )}
        <Sheet paper={paper} pencil={open?.card ?? null} editing={open?.editing ?? null} onDelete={remove}
          onEdit={(q) => { if (!open || confirm("Leave the question you are reviewing? It has not been approved.")) { setDone(""); setError(""); setOpen({ card: q.card, ai: null, flags: {}, transcript: q.transcript, startedAt: null, editing: q.id }); scrollTo(0, 0); } }} />
      </div>
    </main>
  );
}
