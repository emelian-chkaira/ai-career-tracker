import { Logo } from "@/features/jobs/JobCard";
import { FitBadge } from "@/features/fit/FitPanel";
import { COLOR } from "@/features/inbox/InboxPage";
import { label } from "@/shared/lib/format";
import type { PipeJob } from "./pipeline";

const day = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "";

/** One application on one line, like a mail list: company, role and latest e-mail, dates, stage. */
export function PipelineRow({
  job: j,
  stages,
  onOpen,
  onMail,
  onMove,
  expanded = false,
  onToggle,
}: {
  job: PipeJob;
  stages: string[];
  onOpen(): void;
  onMail(): void;
  onMove(stage: string): void;
  expanded?: boolean;
  onToggle?(): void;
}) {
  const due = !!j.follow_up_at && new Date(j.follow_up_at) <= new Date();
  const mail = j.emails?.[0];
  const count = j.emails?.length ?? 0;
  const about = [j.title, j.city || j.location, j.applied_at ? `applied ${day(j.applied_at)}` : null]
    .filter(Boolean)
    .join(" · ");
  return (
    <li className="pl-row" draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", String(j.id))}>
      <span className="pl-lead">
        {onToggle && (
          <button
            type="button"
            className="pl-chev"
            onClick={onToggle}
            aria-expanded={expanded}
            aria-label={`${expanded ? "Collapse" : "Expand"} ${j.title} at ${j.company.name}`}
          >
            {expanded ? "▾" : "▸"}
          </button>
        )}
        <Logo c={j.company} />
      </span>
      <b className="pl-co" title={j.company.name}>
        {j.company.name}
        {count > 1 && (
          <span className="pl-n" title={`${count} e-mails`}>
            {" "}
            {count}
          </span>
        )}
      </b>
      <div className="pl-line">
        <button type="button" className="pl-title" onClick={onOpen} title={about}>
          {j.title}
        </button>
        <FitBadge ai={j.ai} />
        {mail ? (
          <button
            type="button"
            className="pl-mail"
            style={{ ["--c" as string]: COLOR[mail.category] ?? "var(--brand)" }}
            onClick={onMail}
            aria-label={`Read e-mail: ${mail.subject ?? j.title}`}
            title="Read e-mail"
          >
            <em>{label(mail.category)}</em>
            <span>
              <b>{mail.subject || "(no subject)"}</b>
              {mail.summary ? ` – ${mail.summary}` : ""}
            </span>
          </button>
        ) : (
          <span className="pl-nomail">{about === j.title ? "" : about.slice(j.title.length + 3)}</span>
        )}
      </div>
      <span className="pl-when">
        {j.follow_up_at && (
          <span className={due ? "due" : ""} title={j.follow_up_note ?? "Follow up"}>
            ⏰ {day(j.follow_up_at)}
          </span>
        )}
        <span title={mail ? "Latest e-mail" : "Applied"}>{day(mail?.received_at ?? j.applied_at)}</span>
      </span>
      <select value={j.stage ?? ""} onChange={(e) => onMove(e.target.value)} aria-label={`Stage of ${j.title}`}>
        {stages.map((s) => (
          <option key={s} value={s}>
            {label(s)}
          </option>
        ))}
      </select>
      {expanded && (
        <div className="pl-more">
          <p className="small muted">
            {[j.city || j.location, j.applied_at ? `applied ${day(j.applied_at)}` : null].filter(Boolean).join(" · ") ||
              "No details yet"}
            {j.follow_up_at && ` · follow up ${day(j.follow_up_at)}${j.follow_up_note ? `: ${j.follow_up_note}` : ""}`}
          </p>
          {count ? (
            <ul>
              {j.emails!.map((m) => (
                <li key={m.id}>
                  <button
                    type="button"
                    onClick={onMail}
                    style={{ ["--c" as string]: COLOR[m.category] ?? "var(--brand)" }}
                  >
                    <em>{label(m.category)}</em>
                    <span>
                      <b>{m.subject || "(no subject)"}</b>
                      {m.summary ? ` – ${m.summary}` : ""}
                    </span>
                    <time>{day(m.received_at)}</time>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="small muted">No e-mails linked to this application.</p>
          )}
        </div>
      )}
    </li>
  );
}
