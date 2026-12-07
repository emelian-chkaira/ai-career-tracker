/** Step 2: one list, one address per company. Fill the gaps with the lookup services and check the mailboxes exist. */
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { flag } from "@/shared/lib/geo";
import { EmptyState } from "@/shared/ui";
import { Icon } from "@/shared/ui/Icon";
import { clearList, getServiceAccount, runService, updateRow, type List, type Row, type Service } from "./api";
import { errorText, KIND, Step } from "./common";

const SETTINGS = "/profile?tab=integrations";
const VERDICT: Record<string, string> = {
  safe: "✓ mailbox exists",
  role_account: "✓ shared inbox exists",
  catch_all: "server accepts any name",
  unknown: "could not be confirmed",
};
const PAGE = 200;
const VIEWS = {
  found: ["With address", (r: Row) => r.emails.length > 0],
  ready: ["To send", (r: Row) => r.included],
  missing: ["No address", (r: Row) => !r.to],
  all: ["All", () => true],
} as const;

export function AddressStep({
  list,
  running,
  onOpen,
  onChange,
}: {
  list: List;
  running: boolean;
  onOpen(id: number): void;
  onChange(): void;
}) {
  const [view, setView] = useState<keyof typeof VIEWS>("found");
  const [most, setMost] = useState(PAGE); // a long list is drawn a page at a time
  const row = useMutation({
    mutationFn: ({ id, ...body }: { id: number; to?: string; included?: boolean }) => updateRow(id, body),
    onSuccess: onChange,
    onError: (e) => toast.error(errorText(e)),
  });
  const clear = useMutation({ mutationFn: clearList, onSuccess: onChange, onError: (e) => toast.error(errorText(e)) });
  const rows = list.rows;
  const found = rows.filter((r) => r.to);
  const shown = rows.filter(VIEWS[view][1]);
  const copy = () =>
    navigator.clipboard
      .writeText(found.map((r) => `${r.company}\t${r.to}`).join("\n"))
      .then(() => toast.success(`${found.length} addresses copied`));
  return (
    <Step
      n={2}
      title="Check the addresses"
      hint="Picked per company: a hiring inbox, else a named person, else the general inbox. Nothing is guessed."
      actions={
        !!rows.length && (
          <>
            <button className="btn ghost small" disabled={!found.length} onClick={copy}>
              Copy all
            </button>
            <button
              className="btn ghost small"
              disabled={running}
              onClick={() =>
                confirm("Empty this list? Found addresses and sent e-mails are kept.") && clear.mutate(false)
              }
            >
              Clear list
            </button>
          </>
        )
      }
    >
      {!rows.length ? (
        <EmptyState icon={<Icon name="search" size={20} />} title="Your list is empty">
          Choose companies above and press “Find addresses”.
        </EmptyState>
      ) : (
        <>
          <div className="or-services">
            <Lookup
              service="check"
              title="Check the mailboxes"
              by="ZeroBounce"
              waiting={list.check_waiting}
              action="Check"
              running={running}
              onStarted={onChange}
            />
            <Lookup
              service="web"
              title="Search the web"
              by="Tavily"
              waiting={list.web_waiting}
              action="Search"
              running={running}
              onStarted={onChange}
            />
            <Lookup
              service="hunter"
              title="Look up on Hunter"
              by="Hunter.io"
              waiting={list.hunter_waiting}
              action="Look up"
              most={10}
              running={running}
              onStarted={onChange}
            />
          </div>
          <div className="seg" role="group" aria-label="Show">
            {Object.entries(VIEWS).map(([key, [text, test]]) => (
              <button
                key={key}
                className={view === key ? "on" : ""}
                aria-pressed={view === key}
                onClick={() => setView(key as keyof typeof VIEWS)}
              >
                {text} ({rows.filter(test).length})
              </button>
            ))}
          </div>
          <div className="or-scroll">
            <table className="table or-table">
              <thead>
                <tr>
                  <th aria-label="Include" />
                  <th>Company</th>
                  <th>Send to</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {shown.slice(0, most).map((r) => (
                  <AddressRow
                    key={r.company_id}
                    r={r}
                    onOpen={onOpen}
                    onSet={(x) => row.mutate({ id: r.company_id, ...x })}
                  />
                ))}
                {!shown.length && (
                  <tr>
                    <td colSpan={4} className="muted small">
                      Nothing here.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
            {shown.length > most && (
              <button className="btn ghost small" onClick={() => setMost(most + PAGE)}>
                Show more ({shown.length - most} left)
              </button>
            )}
          </div>
        </>
      )}
    </Step>
  );
}

/** One lookup service: what is waiting, what is left of its free allowance, and the button. */
function Lookup({
  service,
  title,
  by,
  waiting,
  action,
  most,
  running,
  onStarted,
}: {
  service: Service;
  title: string;
  by: string;
  waiting: number;
  action: string;
  most?: number;
  running: boolean;
  onStarted(): void;
}) {
  const account = useQuery({
    queryKey: ["outreach", "service", service],
    queryFn: () => getServiceAccount(service),
  });
  const key = account.data?.key;
  const left = account.data?.left ?? null;
  const n = Math.min(waiting, left ?? waiting, most ?? 500);
  const run = useMutation({
    mutationFn: () => runService(service, service === "check" ? undefined : n),
    onSuccess: onStarted,
    onError: (e) => toast.error(errorText(e)),
  });
  return (
    <div className="or-service">
      <b>{title}</b>
      <span className="small muted">
        {waiting}{" "}
        {service === "check"
          ? `address${waiting === 1 ? "" : "es"} unchecked`
          : `compan${waiting === 1 ? "y" : "ies"} without one`}
        {left !== null && ` · ${left} left`}
      </span>
      {key === false ? (
        <Link className="small" to={SETTINGS}>
          Add your {by} key
        </Link>
      ) : (
        <button
          className="btn ghost small"
          disabled={!key || !n || running || run.isPending}
          onClick={() => (!most || confirm(`Use up to ${n} ${by} searches?`)) && run.mutate()}
        >
          {action} {n || ""}
        </button>
      )}
    </div>
  );
}

function AddressRow({
  r,
  onOpen,
  onSet,
}: {
  r: Row;
  onOpen(id: number): void;
  onSet(x: { to?: string; included?: boolean }): void;
}) {
  const entry = r.emails.find((e) => e.email === r.to);
  const good = r.status === "ready" || r.status === "replied";
  return (
    <tr className={r.included ? "on" : ""}>
      <td>
        <input
          type="checkbox"
          aria-label={`Include ${r.company}`}
          checked={r.included}
          disabled={r.status !== "ready" && r.status !== "not confirmed tech"}
          onChange={(e) => onSet({ included: e.target.checked })}
        />
      </td>
      <td>
        <button className="or-link" onClick={() => onOpen(r.company_id)}>
          {r.company}
        </button>
        <div className="small muted">
          {flag(r.country)} {r.city ?? r.country}
          {r.intern_title ? ` · ${r.intern_title}` : ""}
        </div>
        {r.tech && <div className="small muted">{r.tech}</div>}
      </td>
      <td>
        {r.emails.length ? (
          <>
            <select
              value={r.to ?? ""}
              onChange={(e) => onSet({ to: e.target.value })}
              aria-label={`Address at ${r.company}`}
            >
              {!r.to && <option value="">Choose one yourself ({r.emails.length} found)</option>}
              {r.emails.map((e) => (
                <option key={e.email} value={e.email} disabled={e.dead}>
                  {e.email} · {KIND[e.kind]}
                  {e.dead ? " · dead" : ""}
                  {e.check ? " · check first" : ""}
                </option>
              ))}
            </select>
            {entry && (
              <div className="small muted">
                from {entry.source}
                {entry.where.startsWith("http") && (
                  <>
                    {" · "}
                    <a href={entry.where} target="_blank" rel="noreferrer">
                      see where
                    </a>
                  </>
                )}
                {entry.check && <span className="or-warn-text"> · {entry.check}</span>}
              </div>
            )}
          </>
        ) : (
          <span className="small muted">None published</span>
        )}
      </td>
      <td>
        <span className={`chip ${good ? "ok" : r.status === "not confirmed tech" ? "warn" : "plain"}`}>{r.status}</span>
        {r.verdict && <div className="small muted">{VERDICT[r.verdict] ?? r.verdict}</div>}
        {r.note && <div className="small muted">{r.note}</div>}
      </td>
    </tr>
  );
}
