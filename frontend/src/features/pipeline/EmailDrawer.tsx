import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { label } from "@/shared/lib/format";
import { Drawer } from "@/shared/ui/kit";
import { errText } from "@/features/ai/AiPanel";
import { COLOR } from "@/features/inbox/InboxPage";
import type { PipeEmail, PipeJob } from "./pipeline";
import { getEmailMessage } from "./api";

export const mailDay = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";

/** The e-mail itself, asked from Gmail only when opened. The app does not keep the text. */
function Letter({ mail }: { mail: PipeEmail }) {
  const q = useQuery({
    queryKey: ["mail-message", mail.id],
    retry: false,
    staleTime: 300_000,
    queryFn: () => getEmailMessage(mail.id),
  });
  return (
    <article className="pl-letter">
      <h3>{mail.subject || "(no subject)"}</h3>
      <div className="small muted">
        {mail.sender}
        {mail.received_at ? ` · ${mailDay(mail.received_at)}` : ""}
      </div>
      {q.isLoading && <div className="small muted">Opening the e-mail from Gmail…</div>}
      {q.data && <div className="pl-body">{q.data.body || "This e-mail has no readable text."}</div>}
      {q.isError && (
        <>
          {mail.summary && <div className="pl-body">{mail.summary}</div>}
          <div className="small err">{errText(q.error)}</div>
        </>
      )}
      <div className="small">
        <a href={mail.link} target="_blank" rel="noreferrer">
          Open in Gmail ↗
        </a>
        {q.data && <span className="muted"> · read live from your mailbox, not saved by this app</span>}
      </div>
    </article>
  );
}

export function EmailDrawer({ job, onClose }: { job: PipeJob; onClose(): void }) {
  const mails = job.emails ?? [];
  const [sel, setSel] = useState(mails[0]?.id);
  const cur = mails.find((m) => m.id === sel) ?? mails[0];
  return (
    <Drawer
      open
      onOpenChange={(o) => {
        if (!o) onClose();
      }}
      title={`${job.company.name} · ${job.title}`}
      size={640}
    >
      {mails.length > 1 && (
        <div className="pl-maillist">
          {mails.map((m) => (
            <button
              key={m.id}
              className={m.id === cur?.id ? "on" : ""}
              aria-pressed={m.id === cur?.id}
              style={{ ["--c" as string]: COLOR[m.category] ?? "var(--brand)" }}
              onClick={() => setSel(m.id)}
            >
              <i aria-hidden />
              <b>{m.subject || "(no subject)"}</b>
              <span className="small muted">
                {label(m.category)} · {mailDay(m.received_at)}
              </span>
            </button>
          ))}
        </div>
      )}
      {cur ? <Letter key={cur.id} mail={cur} /> : <div className="muted">No e-mail is linked to this job.</div>}
    </Drawer>
  );
}
