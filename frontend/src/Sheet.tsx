import { Card, Paper, Question } from "./api";

function Item({ card, n }: { card: Card; n: string }) {
  return (
    <>
      <span className="no">{n}</span>
      <div className="body">
        <p>{card.question || "…"}</p>
        {card.options.length > 0 && <ol className="opts">{card.options.map((o, i) => <li key={i}><span>({o.label})</span> {o.text}</li>)}</ol>}
        {card.pairs.length > 0 && <table className="pairs"><tbody>{card.pairs.map((p, i) => <tr key={i}><td>{p.left}</td><td>{p.right}</td></tr>)}</tbody></table>}
        {card.answer && <p className="ans">Answer: {card.answer}</p>}
      </div>
      <span className="marks" aria-label={`${card.marks ?? "no"} marks`}>[{card.marks ?? "?"}]</span>
    </>
  );
}

/** The paper as it will read in print. The question being reviewed is shown in pencil. */
export function Sheet({ paper, pencil, editing, onEdit, onDelete }: { paper: Paper; pencil: Card | null; editing: string | null; onEdit: (q: Question) => void; onDelete: (q: Question) => void }) {
  return (
    <article className="sheet" lang={paper.language}>
      <header><h2>{paper.title}</h2><p><span>{paper.subject}</span><span>Total marks: {paper.total_marks}</span></p></header>
      {!paper.questions.length && !pencil && <p className="blank">Approved questions appear here.</p>}
      <ol className="items">
        {paper.questions.map((q) => (
          <li key={q.id} className={q.id === editing ? "pencil" : ""}>
            <Item card={q.id === editing && pencil ? pencil : q.card} n={q.card.number ? `${q.card.number}.` : "–"} />
            {!editing && <div className="tools"><button className="link" onClick={() => onEdit(q)}>Edit</button><button className="link danger" onClick={() => onDelete(q)}>Delete</button></div>}
          </li>
        ))}
        {pencil && !editing && <li className="pencil"><Item card={pencil} n={pencil.number ? `${pencil.number}.` : "–"} /></li>}
      </ol>
    </article>
  );
}
