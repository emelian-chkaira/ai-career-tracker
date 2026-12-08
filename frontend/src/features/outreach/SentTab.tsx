/** What you sent or saved as drafts, who replied, and what is due for a follow-up. */
import { Fragment, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { EmptyState } from "@/shared/ui";
import { Icon } from "@/shared/ui/Icon";
import { checkReplies, forgetMessage, getMessages, type Msg } from "./api";
import { errorText, shortDay } from "./common";

export function MsgTable({
  msgs,
  onFollowUp,
  onOpen,
}: {
  msgs: Msg[];
  onFollowUp?(m: Msg): void;
  onOpen?(id: number): void;
}) {
  const qc = useQueryClient();
  const [open, setOpen] = useState<string | null>(null);
  const forget = useMutation({
    mutationFn: forgetMessage,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["outreach"] }),
  });
  return (
    <table className="table or-table">
      <thead>
        <tr>
          <th>Date</th>
          {onOpen && <th>Company</th>}
          <th>To</th>
          <th>Subject</th>
          <th>Status</th>
          <th />
        </tr>
      </thead>
      <tbody>
        {msgs.map((m) => (
          <Fragment key={m.id}>
            <tr>
              <td className="small">{shortDay(m.sent_at || m.created_at)}</td>
              {onOpen && (
                <td>
                  <button className="or-link" onClick={() => onOpen(m.company_id)}>
                    {m.company}
                  </button>
                </td>
              )}
              <td className="small">{m.to}</td>
              <td>
                <button className="or-link" onClick={() => setOpen(open === m.id ? null : m.id)}>
                  {m.subject}
                </button>
                {m.follow_up_of && <span className="small muted"> (follow-up)</span>}
                {m.answers.map((a) => (
                  <div key={a.link + a.at} className="small muted">
                    ↳ {a.kind === "auto" ? "Automatic: " : a.kind === "bounce" ? "Not delivered: " : ""}
                    <a href={a.link} target="_blank" rel="noreferrer">
                      {a.subject || "(no subject)"}
                    </a>{" "}
                    from {a.from.replace(/\s*<.*>/, "").replace(/"/g, "") || a.from}, {shortDay(a.at)}
                  </div>
                ))}
              </td>
              <td>
                {m.replied ? (
                  <span className="chip ok">replied</span>
                ) : m.answers.some((a) => a.kind === "bounce") ? (
                  <span className="chip warn">not delivered</span>
                ) : m.status === "draft" ? (
                  <span className="chip plain">draft in Gmail</span>
                ) : m.follow_up_due ? (
                  <span className="chip warn">follow up</span>
                ) : m.followed_up ? (
                  <span className="chip plain">followed up</span>
                ) : (
                  <span className="chip plain">sent</span>
                )}
              </td>
              <td className="or-acts">
                {m.follow_up_due && onFollowUp && (
                  <button className="btn ghost small" onClick={() => onFollowUp(m)}>
                    Write follow-up
                  </button>
                )}
                {m.follow_up_due && onOpen && (
                  <button className="btn ghost small" onClick={() => onOpen(m.company_id)}>
                    Open
                  </button>
                )}
                <button
                  className="btn ghost small"
                  title="Removes it from this list; Gmail keeps the e-mail"
                  onClick={() => confirm("Remove from this list? Gmail keeps the e-mail.") && forget.mutate(m.id)}
                >
                  ✕
                </button>
              </td>
            </tr>
            {open === m.id && (
              <tr>
                <td colSpan={onOpen ? 6 : 5}>
                  <pre className="or-body">{m.body}</pre>
                  <div className="small muted">
                    From {m.from}
                    {m.attached_cv ? " · CV attached" : ""}
                  </div>
                </td>
              </tr>
            )}
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}

export function SentTab({ onOpen }: { onOpen(id: number): void }) {
  const qc = useQueryClient();
  const msgs = useQuery({ queryKey: ["outreach", "messages"], queryFn: getMessages });
  const check = useMutation({
    mutationFn: checkReplies,
    onSuccess: (r) => {
      const extra = [
        r.automatic && `${r.automatic} automatic`,
        r.bounced && `${r.bounced} not delivered`,
        r.errors && `${r.errors} failed`,
      ].filter(Boolean);
      toast.success([`Checked ${r.checked}: ${r.replied} with a reply`, ...extra].join(", "));
      qc.invalidateQueries({ queryKey: ["outreach"] });
    },
    onError: (e) => toast.error(errorText(e)),
  });
  const list = msgs.data ?? [];
  return (
    <div className="card stack">
      <div className="row">
        <p className="small muted or-grow">
          A follow-up is due 7 days after an e-mail with no answer. Send one follow-up at most, then move on.
        </p>
        <button className="btn small" disabled={check.isPending} onClick={() => check.mutate()}>
          {check.isPending ? "Checking Gmail…" : "Check for replies"}
        </button>
      </div>
      {msgs.isLoading ? (
        <p className="muted">Loading…</p>
      ) : list.length ? (
        <div className="or-scroll">
          <MsgTable msgs={list} onOpen={onOpen} />
        </div>
      ) : (
        <EmptyState icon={<Icon name="send" size={20} />} title="Nothing sent yet">
          E-mails you send or save as drafts appear here, with their replies.
        </EmptyState>
      )}
    </div>
  );
}
