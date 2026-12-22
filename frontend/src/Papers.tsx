import { FormEvent, useEffect, useState } from "react";
import { LANGS, Lang, Paper, PaperInfo, QType, TYPES, api } from "./api";

export function PaperForm({ initial, action, onSave, onCancel }: { initial?: PaperInfo; action: string; onSave: (p: PaperInfo) => Promise<void>; onCancel: () => void }) {
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget), mix: PaperInfo["mix"] = {};
    for (const t of Object.keys(TYPES) as QType[]) if (Number(f.get(t)) > 0) mix[t] = Number(f.get(t));
    setBusy(true); setError("");
    try { await onSave({ title: String(f.get("title")).trim(), subject: String(f.get("subject")).trim(), language: f.get("language") as Lang, total_marks: Number(f.get("total_marks")), mix }); }
    catch (x) { setError((x as Error).message); setBusy(false); }
  }
  return (
    <form className="panel stack" onSubmit={submit}>
      <label>Paper title<input name="title" defaultValue={initial?.title} placeholder="Unit test 2, Class 7" maxLength={200} required autoFocus /></label>
      <div className="row">
        <label>Subject<input name="subject" defaultValue={initial?.subject} placeholder="Science" maxLength={100} required /></label>
        <label>Language you will speak<select name="language" defaultValue={initial?.language ?? "en"}>{Object.entries(LANGS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label className="narrow">Total marks<input name="total_marks" type="number" min={1} max={1000} defaultValue={initial?.total_marks ?? 20} required /></label>
      </div>
      <fieldset>
        <legend>How many of each type? Leave blank if you haven't decided.</legend>
        <div className="mix">{(Object.keys(TYPES) as QType[]).map((t) => <label key={t}>{TYPES[t]}<input name={t} type="number" min={0} max={200} defaultValue={initial?.mix[t]} /></label>)}</div>
      </fieldset>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="actions"><button className="primary" disabled={busy}>{action}</button><button type="button" onClick={onCancel}>Cancel</button></div>
    </form>
  );
}

export function Papers() {
  const [papers, setPapers] = useState<Paper[]>(), [adding, setAdding] = useState(false), [error, setError] = useState("");
  useEffect(() => { api<Paper[]>("/papers").then(setPapers, (e) => setError(e.message)); }, []);
  async function remove(p: Paper) {
    if (!confirm(`Delete “${p.title}” and its ${p.count} questions? This can't be undone.`)) return;
    try { await api(`/papers/${p.id}`, "DELETE"); setPapers((l) => l?.filter((x) => x.id !== p.id)); } catch (e) { setError((e as Error).message); }
  }
  return (
    <main className="page">
      <div className="head"><h1>Your papers</h1>{!adding && <button className="primary" onClick={() => setAdding(true)}>New paper</button>}</div>
      {error && <p className="error" role="alert">{error}</p>}
      {adding && <PaperForm action="Create paper" onCancel={() => setAdding(false)} onSave={async (p) => { location.hash = `#/paper/${(await api<Paper>("/papers", "POST", p)).id}`; }} />}
      {papers?.length === 0 && !adding && <p className="empty">No papers yet. Create one, then start dictating questions.</p>}
      <ul className="papers">
        {papers?.map((p) => (
          <li key={p.id}>
            <a href={`#/paper/${p.id}`}><strong lang={p.language}>{p.title}</strong><span>{p.subject}, {LANGS[p.language]}</span></a>
            <span className="tally">{p.count} question{p.count === 1 ? "" : "s"}<br />{p.checks.marks} of {p.total_marks} marks</span>
            <button className="link danger" onClick={() => remove(p)} aria-label={`Delete ${p.title}`}>Delete</button>
          </li>
        ))}
      </ul>
    </main>
  );
}
