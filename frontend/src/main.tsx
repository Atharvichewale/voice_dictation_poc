import "@fontsource/mukta/400.css";
import "@fontsource/mukta/600.css";
import "@fontsource/tiro-devanagari-hindi/400.css";
import "@fontsource/tiro-devanagari-marathi/400.css";
import "./styles.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Admin } from "./Admin";
import { Me, api } from "./api";
import { Login } from "./Login";
import { Papers } from "./Papers";
import { Workspace } from "./Workspace";

function useHash() {
  const [hash, set] = useState(location.hash);
  useEffect(() => {
    const f = () => { set(location.hash); scrollTo(0, 0); };
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);
  return hash.replace(/^#\/?/, "").split("/");
}

function App() {
  const [me, setMe] = useState<Me | null | undefined>();
  const [page, id] = useHash();
  useEffect(() => {
    api<Me>("/me").then(setMe, () => setMe(null));
    const out = () => setMe(null);
    addEventListener("signed-out", out);
    return () => removeEventListener("signed-out", out);
  }, []);
  if (me === undefined) return null;
  if (!me) return <Login onLogin={setMe} />;
  return (
    <>
      <header className="bar">
        <a className="brand" href="#/">Test papers</a>
        <nav>
          {me.is_admin && <a href="#/admin">Teachers and report</a>}
          <button className="link" onClick={() => api("/logout", "POST").finally(() => { location.hash = ""; setMe(null); })}>Log out {me.username}</button>
        </nav>
      </header>
      {page === "paper" && id ? <Workspace key={id} id={id} /> : page === "admin" && me.is_admin ? <Admin /> : <Papers />}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
