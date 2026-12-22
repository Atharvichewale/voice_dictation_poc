import { FormEvent, useEffect, useState } from "react";
import { Me, api } from "./api";

interface Stats { questions: number; no_edits: number; median_seconds: number | null; weeks_used: number }
interface Report {
  overall: Stats; typing_baseline_s: number | null; teachers: (Stats & { username: string })[]; edited_fields: Record<string, number>;
  audio: { recorded_s: number; billed_s: number; estimated_cost: number };
}
const share = (s: Stats) => s.questions ? `${s.no_edits} of ${s.questions} (${Math.round((100 * s.no_edits) / s.questions)}%)` : "none yet";
const secs = (n: number | null) => (n === null ? "not timed" : `${Math.round(n)} s`);

export function Admin() {
  const [teachers, setTeachers] = useState<Me[]>([]), [r, setReport] = useState<Report>(), [msg, setMsg] = useState(""), [error, setError] = useState("");
  const load = () => Promise.all([api<Me[]>("/teachers").then(setTeachers), api<Report>("/report").then(setReport)]).catch((e) => setError(e.message));
  useEffect(() => { void load(); }, []);
  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, f = new FormData(form);
    setError(""); setMsg("");
    try { const t = await api<Me>("/teachers", "POST", { username: f.get("new_username"), password: f.get("new_password") }); setMsg(`Added ${t.username}.`); form.reset(); void load(); }
    catch (x) { setError((x as Error).message); }
  }
  async function reset(t: Me) {
    const password = prompt(`New password for ${t.username} (at least 8 characters). They will be logged out.`);
    if (!password) return;
    setError(""); setMsg("");
    try { await api(`/teachers/${t.id}/password`, "PUT", { password }); setMsg(`Changed the password for ${t.username}.`); } catch (x) { setError((x as Error).message); }
  }
  const faster = r?.typing_baseline_s && r.overall.median_seconds !== null ? Math.round(100 * (1 - r.overall.median_seconds / r.typing_baseline_s)) : null;
  return (
    <main className="page">
      <h1>Teachers and report</h1>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="note" role="status">{msg}</p>}
      <section>
        <h2>Teachers</h2>
        <ul className="plain">{teachers.map((t) => <li key={t.id}>{t.username}{t.is_admin && " (administrator)"} <button className="link" onClick={() => reset(t)}>Change password</button></li>)}</ul>
        <form className="row" onSubmit={add}>
          <label>Username<input name="new_username" pattern="[A-Za-z0-9._\-]+" minLength={2} autoComplete="off" autoCapitalize="none" required /></label>
          <label>Password<input name="new_password" type="password" minLength={8} autoComplete="new-password" required /></label>
          <button className="primary">Add teacher</button>
        </form>
      </section>
      {r && (
        <section>
          <h2>Pilot report</h2>
          <div className="scroll"><table>
            <thead><tr><th>Measure</th><th>Target</th><th>So far</th></tr></thead>
            <tbody>
              <tr><td>Questions saved with no edits</td><td>70% or more</td><td>{share(r.overall)}</td></tr>
              <tr><td>Time per question, including review</td><td>40% faster than typing</td><td>{secs(r.overall.median_seconds)} median{faster !== null ? `, ${faster}% faster` : ". Set TYPING_BASELINE_S to compare."}</td></tr>
              <tr><td>Teachers who came back in a second week</td><td>3 of 5</td><td>{r.teachers.filter((t) => t.weeks_used > 1).length} of {r.teachers.length}</td></tr>
              <tr><td>Speech used</td><td></td><td>{(r.audio.billed_s / 60).toFixed(1)} min after silence removal, from {(r.audio.recorded_s / 60).toFixed(1)} min. About ₹{r.audio.estimated_cost} on a paid API.</td></tr>
            </tbody>
          </table></div>
          {r.teachers.length > 0 && <div className="scroll"><table>
            <thead><tr><th>Teacher</th><th>Saved with no edits</th><th>Median time</th><th>Weeks used</th></tr></thead>
            <tbody>{r.teachers.map((t) => <tr key={t.username}><td>{t.username}</td><td>{share(t)}</td><td>{secs(t.median_seconds)}</td><td>{t.weeks_used}</td></tr>)}</tbody>
          </table></div>}
          {Object.keys(r.edited_fields).length > 0 && <p>Fields teachers corrected most: {Object.entries(r.edited_fields).map(([k, v]) => `${k} (${v})`).join(", ")}.</p>}
        </section>
      )}
    </main>
  );
}
