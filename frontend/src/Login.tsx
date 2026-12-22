import { FormEvent, useState } from "react";
import { Me, api } from "./api";

export function Login({ onLogin }: { onLogin: (m: Me) => void }) {
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true); setError("");
    try { onLogin(await api<Me>("/login", "POST", { username: f.get("username"), password: f.get("password") })); }
    catch (x) { setError((x as Error).message); setBusy(false); }
  }
  return (
    <main className="login">
      <h1>Say the question.<br />Get the paper.</h1>
      <p>Dictate in English, Hindi or Marathi. Check each question, approve it, and export the finished test paper.</p>
      <form onSubmit={submit} className="stack">
        <label>Username<input name="username" autoComplete="username" autoCapitalize="none" required /></label>
        <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>Log in</button>
      </form>
    </main>
  );
}
