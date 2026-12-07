/** One company at a time: its addresses and a personal e-mail written for it. */
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { EmptyState } from "@/shared/ui";
import { Icon } from "@/shared/ui/Icon";
import {
  addAddress,
  findAddresses,
  getCompany,
  searchCompanies,
  sendMail,
  writeDraft,
  type CompanyDetail,
  type Found,
  type Msg,
  type Status,
} from "./api";
import { errorText, KIND, shortDay } from "./common";
import { MsgTable } from "./SentTab";

const LANGS = ["English", "Dutch", "German", "Italian", "French", "Spanish"];

export function CompanyTab({ id, status, onPick }: { id: number | null; status?: Status; onPick(id: number): void }) {
  return (
    <div className="or-split">
      <CompanyList selected={id} onPick={onPick} />
      {id ? (
        <CompanyPanel key={id} id={id} status={status} />
      ) : (
        <div className="card">
          <EmptyState icon={<Icon name="company" size={20} />} title="Pick a company">
            Its addresses come from its own job postings, people who e-mailed you, and its website.
          </EmptyState>
        </div>
      )}
    </div>
  );
}

function CompanyList({ selected, onPick }: { selected: number | null; onPick(id: number): void }) {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setTerm(q), 250);
    return () => clearTimeout(t);
  }, [q]);
  const list = useQuery({ queryKey: ["outreach", "companies", term], queryFn: () => searchCompanies(term) });
  return (
    <aside className="card or-list">
      <input
        type="search"
        placeholder="Search a company…"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        aria-label="Search companies"
        autoFocus
      />
      {!term && <div className="small muted">Companies you already worked on</div>}
      {list.isLoading && <p className="muted small">Loading…</p>}
      {list.data?.length === 0 && (
        <p className="muted small">{term ? "No company with that name." : "None yet. Search one above."}</p>
      )}
      <ul>
        {list.data?.map((c) => (
          <li key={c.id}>
            <button className={selected === c.id ? "on" : ""} onClick={() => onPick(c.id)}>
              <span className="or-cname">{c.name}</span>
              <span className="small muted">
                {[c.city, c.country].filter(Boolean).join(", ")}
                {c.jobs ? ` · ${c.jobs} open job${c.jobs > 1 ? "s" : ""}` : ""}
              </span>
              {c.outreach && (
                <span className="small">
                  {c.outreach.replied ? (
                    <span className="chip ok">replied</span>
                  ) : c.outreach.sent ? (
                    <span className="chip plain">sent {c.outreach.sent}</span>
                  ) : c.outreach.drafts ? (
                    <span className="chip plain">draft</span>
                  ) : c.outreach.found ? (
                    <span className="chip plain">
                      {c.outreach.found} address{c.outreach.found > 1 ? "es" : ""}
                    </span>
                  ) : null}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}

type Compose = {
  to: string;
  to_name: string;
  job_id: number | null;
  language: string;
  notes: string;
  subject: string;
  body: string;
  warnings: string[];
  attach_cv: boolean;
  follow_up_of: string | null;
};
const EMPTY: Compose = {
  to: "",
  to_name: "",
  job_id: null,
  language: "English",
  notes: "",
  subject: "",
  body: "",
  warnings: [],
  attach_cv: true,
  follow_up_of: null,
};

function CompanyPanel({ id, status }: { id: number; status?: Status }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["outreach", "company", id], queryFn: () => getCompany(id) });
  const [c, setC] = useState<Compose>(EMPTY);
  const [consent, setConsent] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: ["outreach"] });
  const find = useMutation({
    mutationFn: (hunter: boolean) => findAddresses(id, hunter),
    onSuccess: (r) => {
      refresh();
      toast.success(`${r.emails.length} address${r.emails.length === 1 ? "" : "es"} found`);
    },
    onError: (e) => toast.error(errorText(e)),
  });
  const write = useMutation({
    mutationFn: () =>
      writeDraft({
        company_id: id,
        job_id: c.job_id,
        to_name: c.to_name,
        notes: c.notes,
        language: c.language,
        consent,
        follow_up_of: c.follow_up_of,
      }),
    onSuccess: (d) => setC((x) => ({ ...x, subject: d.subject, body: d.body, warnings: d.warnings })),
    onError: (e) => toast.error(errorText(e)),
  });
  const send = useMutation({
    mutationFn: ({ mode, force }: { mode: "send" | "draft"; force?: boolean }) =>
      sendMail({
        company_id: id,
        job_id: c.job_id,
        to: c.to,
        to_name: c.to_name,
        subject: c.subject,
        body: c.body,
        attach_cv: c.attach_cv && !c.follow_up_of,
        mode,
        follow_up_of: c.follow_up_of,
        force,
      }),
    onSuccess: (m) => {
      toast.success(m.status === "sent" ? `Sent to ${m.to}` : "Saved as a draft in Gmail");
      setC(EMPTY);
      refresh();
    },
    onError: (e, v) => {
      const msg = errorText(e);
      if (msg.startsWith("You e-mailed") && v.mode === "send" && confirm(msg + "\n\nSend anyway?"))
        send.mutate({ ...v, force: true });
      else toast.error(msg);
    },
  });
  if (q.isLoading) return <div className="skel" style={{ height: 220 }} />;
  if (q.error || !q.data) return <div className="card err">{errorText(q.error)}</div>;
  const co = q.data;
  const ready = c.to && c.subject && c.body.length >= 40;
  const doSend = () => {
    const what = `Send "${c.subject}" to ${c.to}${status?.gmail[0] ? ` from ${status.gmail[0]}` : ""}?`;
    if (confirm(what)) send.mutate({ mode: "send" });
  };
  const followUp = (m: Msg) => {
    setC({ ...EMPTY, to: m.to, to_name: m.to_name, subject: "Re: " + m.subject, follow_up_of: m.id, attach_cv: false });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  return (
    <section className="stack or-main">
      <div className="card">
        <div className="or-cohead">
          <div>
            <h2>{co.name}</h2>
            <div className="small muted">
              {[co.city, co.country].filter(Boolean).join(", ")}
              {co.website && (
                <>
                  {" · "}
                  <a href={co.website} target="_blank" rel="noreferrer">
                    {co.website.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")}
                  </a>
                </>
              )}
              {co.careers_url && (
                <>
                  {" · "}
                  <a href={co.careers_url} target="_blank" rel="noreferrer">
                    careers page
                  </a>
                </>
              )}
            </div>
          </div>
          <div className="row">
            <button className="btn small" disabled={find.isPending} onClick={() => find.mutate(false)}>
              {find.isPending ? "Searching…" : co.contacts ? "Search again" : "Find e-mail addresses"}
            </button>
            {status?.hunter && (
              <button
                className="btn ghost small"
                disabled={find.isPending}
                onClick={() => find.mutate(true)}
                title="Uses one Hunter.io credit"
              >
                + Hunter.io
              </button>
            )}
          </div>
        </div>
        {co.description && <p className="small muted or-desc">{co.description}</p>}
        <Addresses co={co} picked={c.to} onUse={(f) => setC((x) => ({ ...x, to: f.email, to_name: f.name || "" }))} />
      </div>

      <div className="card stack or-compose">
        <h3>{c.follow_up_of ? "Follow-up" : "New e-mail"}</h3>
        <div className="or-grid">
          <label>
            To
            <input
              type="email"
              value={c.to}
              onChange={(e) => setC({ ...c, to: e.target.value })}
              placeholder="pick an address above"
            />
          </label>
          <label>
            Their name (optional)
            <input type="text" value={c.to_name} onChange={(e) => setC({ ...c, to_name: e.target.value })} />
          </label>
          {!c.follow_up_of && (
            <label>
              About
              <select
                value={c.job_id ?? ""}
                onChange={(e) => setC({ ...c, job_id: e.target.value ? Number(e.target.value) : null })}
              >
                <option value="">No specific job (speculative)</option>
                {co.jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Language
            <select value={c.language} onChange={(e) => setC({ ...c, language: e.target.value })}>
              {LANGS.map((l) => (
                <option key={l}>{l}</option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Notes for the AI (optional)
          <textarea
            rows={2}
            value={c.notes}
            onChange={(e) => setC({ ...c, notes: e.target.value })}
            placeholder="e.g. internship from March 2027, 6 months, thesis or non-thesis; I met them at a fair"
          />
        </label>
        <div className="row">
          <button className="btn small" disabled={write.isPending} onClick={() => write.mutate()}>
            {write.isPending ? "Writing…" : status?.ai ? "Write with AI" : "Start from a template"}
          </button>
          {status?.ai_external && (
            <label className="small or-inline">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
              Send my CV to my AI provider to write it
            </label>
          )}
          {c.follow_up_of && (
            <button className="btn ghost small" onClick={() => setC(EMPTY)}>
              Cancel follow-up
            </button>
          )}
        </div>
        <label>
          Subject
          <input type="text" value={c.subject} onChange={(e) => setC({ ...c, subject: e.target.value })} />
        </label>
        <label>
          Message
          <textarea rows={12} value={c.body} onChange={(e) => setC({ ...c, body: e.target.value })} />
        </label>
        {status?.signature && <div className="small muted">Your signature is added under the message.</div>}
        {!!c.warnings.length && (
          <div className="or-note warn">
            <b>Check before sending:</b> {c.warnings.join("; ")}
          </div>
        )}
        <div className="row or-actions">
          {!c.follow_up_of && (
            <label className="small or-inline">
              <input
                type="checkbox"
                checked={c.attach_cv}
                onChange={(e) => setC({ ...c, attach_cv: e.target.checked })}
              />
              Attach {status?.cv_file?.name ?? "CV (upload it in Settings, Integrations)"}
            </label>
          )}
          <span className="or-grow" />
          <button
            className="btn ghost small"
            disabled={!ready || send.isPending}
            onClick={() => send.mutate({ mode: "draft" })}
          >
            Save as Gmail draft
          </button>
          <button className="btn small" disabled={!ready || send.isPending} onClick={doSend}>
            {send.isPending ? "Sending…" : "Send"}
          </button>
        </div>
      </div>

      {!!co.messages.length && (
        <div className="card">
          <h3>E-mails to {co.name}</h3>
          <MsgTable msgs={co.messages} onFollowUp={followUp} />
        </div>
      )}
    </section>
  );
}

function Addresses({ co, picked, onUse }: { co: CompanyDetail; picked: string; onUse(f: Found): void }) {
  const qc = useQueryClient();
  const [more, setMore] = useState(false);
  const [add, setAdd] = useState({ email: "", name: "", note: "" });
  const addM = useMutation({
    mutationFn: () => addAddress(co.id, add),
    onSuccess: () => {
      setAdd({ email: "", name: "", note: "" });
      qc.invalidateQueries({ queryKey: ["outreach", "company", co.id] });
    },
    onError: (e) => toast.error(errorText(e)),
  });
  const all = co.contacts?.emails ?? [];
  const good = all.filter((f) => !f.check && (f.own_domain || f.source !== "website"));
  const doubtful = all.filter((f) => f.check || (!f.own_domain && f.source === "website"));
  if (!co.contacts)
    return (
      <p className="small muted">
        Press <b>Find e-mail addresses</b>. It reads this company's job postings, e-mails it sent you, and its own
        contact, careers and about pages. Nothing is guessed.
      </p>
    );
  const row = (f: Found) => (
    <li key={f.email} className={picked === f.email ? "on" : ""}>
      <div>
        <b>{f.email}</b> <span className={`chip ${f.kind === "hiring" ? "ok" : "plain"}`}>{KIND[f.kind]}</span>{" "}
        <span className="small muted">{f.source}</span>
        {(f.name || f.note) && <div className="small">{[f.name, f.note].filter(Boolean).join(" · ")}</div>}
        {f.check && <div className="small or-warn-text">{f.check}</div>}
        {f.where?.startsWith("http") && (
          <a className="small" href={f.where} target="_blank" rel="noreferrer">
            where it was found
          </a>
        )}
      </div>
      <button className="btn ghost small" onClick={() => onUse(f)}>
        Use
      </button>
    </li>
  );
  return (
    <div className="stack or-found">
      <div className="small muted">
        {co.contacts.notes.join(" ")} Searched {shortDay(co.contacts.found_at)}.
      </div>
      {good.length ? (
        <ul className="or-emails">{good.map(row)}</ul>
      ) : (
        <p className="small">
          No hiring address found. Try the LinkedIn links below, or the careers page's application form.
        </p>
      )}
      {!!doubtful.length && (
        <div>
          <button className="or-link small" onClick={() => setMore(!more)}>
            {more ? "Hide" : "Show"} {doubtful.length} address{doubtful.length > 1 ? "es" : ""} to check first
          </button>
          {more && <ul className="or-emails">{doubtful.map(row)}</ul>}
        </div>
      )}
      <div className="row small">
        {co.contacts.links.map((l) => (
          <a key={l.url} href={l.url} target="_blank" rel="noreferrer">
            {l.label} ↗
          </a>
        ))}
      </div>
      <form
        className="row or-add"
        onSubmit={(e) => {
          e.preventDefault();
          addM.mutate();
        }}
      >
        <input
          type="email"
          placeholder="Add an address you found yourself"
          value={add.email}
          onChange={(e) => setAdd({ ...add, email: e.target.value })}
          required
        />
        <input
          type="text"
          placeholder="Name (optional)"
          value={add.name}
          onChange={(e) => setAdd({ ...add, name: e.target.value })}
        />
        <button className="btn ghost small" disabled={addM.isPending}>
          Add
        </button>
      </form>
    </div>
  );
}
