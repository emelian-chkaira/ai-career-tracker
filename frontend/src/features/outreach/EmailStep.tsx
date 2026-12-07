/** Step 3: one text, filled in per company, with a preview; send it or save the copies as Gmail drafts. */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { getPreview, runCampaign, saveTemplate, type List, type Status } from "./api";
import { errorText, Step } from "./common";

export function EmailStep({
  list,
  running,
  status,
  onStarted,
}: {
  list: List;
  running: boolean;
  status?: Status;
  onStarted(): void;
}) {
  const qc = useQueryClient();
  const [tpl, setTpl] = useState(list.template);
  const [attach, setAttach] = useState(true);
  const [pid, setPid] = useState<number | null>(null);
  const dirty = tpl.subject !== list.template.subject || tpl.body !== list.template.body;
  const ticked = list.rows.filter((r) => r.included);
  const withAddress = list.rows.filter((r) => r.to);
  const previewId = withAddress.find((r) => r.company_id === pid)?.company_id ?? withAddress[0]?.company_id ?? null;
  const preview = useQuery({
    queryKey: ["outreach", "preview", previewId, list.template, status?.signature],
    queryFn: () => getPreview(previewId!),
    enabled: previewId !== null,
  });
  const save = useMutation({
    mutationFn: () => saveTemplate(tpl),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["outreach"] });
      toast.success("E-mail saved");
    },
    onError: (e) => toast.error(errorText(e)),
  });
  const run = useMutation({
    mutationFn: (mode: "send" | "draft") =>
      runCampaign(
        mode,
        ticked.map((r) => r.company_id),
        attach,
      ),
    onSuccess: onStarted,
    onError: (e) => toast.error(errorText(e)),
  });
  const left = Math.max(0, (status?.daily_cap ?? 0) - (status?.sent_today ?? 0));
  const sendNow = Math.min(left, ticked.length);
  const blocked = running || run.isPending || dirty || !!list.problems.length || !ticked.length;
  const send = () => {
    const later = ticked.length - sendNow;
    const text =
      `Send ${sendNow} e-mail(s) from ${status?.gmail[0] ?? "your Gmail"}, one per company` +
      `${attach ? ", with your CV attached" : ""}?` +
      (later ? `\n\n${later} more stay ticked for another day (daily limit ${status?.daily_cap}).` : "") +
      "\n\nSent e-mails cannot be taken back.";
    if (confirm(text)) run.mutate("send");
  };
  return (
    <Step n={3} title="Write and send" hint="Everyone gets their own copy, with their name and opening filled in.">
      <div className="or-two">
        <div className="stack or-editor">
          <label className="or-field">
            <span>Subject</span>
            <input type="text" value={tpl.subject} onChange={(e) => setTpl({ ...tpl, subject: e.target.value })} />
          </label>
          <label className="or-field">
            <span>Message</span>
            <textarea rows={18} value={tpl.body} onChange={(e) => setTpl({ ...tpl, body: e.target.value })} />
          </label>
          <div className="small muted">
            Filled in per company: <code>{"{greeting}"}</code> <code>{"{company}"}</code> <code>{"{role_line}"}</code>{" "}
            <code>{"{my_name}"}</code>
          </div>
          <div className="row">
            <button className="btn small" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>
              Save e-mail
            </button>
            {dirty && <span className="small or-warn-text">Save before sending.</span>}
          </div>
        </div>
        <div className="stack">
          <label className="or-field">
            <span>Preview for</span>
            <select value={previewId ?? ""} onChange={(e) => setPid(Number(e.target.value))}>
              {!withAddress.length && <option value="">no company with an address yet</option>}
              {withAddress.map((r) => (
                <option key={r.company_id} value={r.company_id}>
                  {r.company}
                </option>
              ))}
            </select>
          </label>
          <div className="or-mail">
            {preview.data && previewId !== null ? (
              <>
                <div className="or-mail-head">
                  <div>
                    <span className="muted">To</span> {preview.data.to ?? "no address"}
                  </div>
                  <b>{preview.data.subject}</b>
                </div>
                <div className="or-mail-body">{preview.data.body}</div>
              </>
            ) : (
              <p className="muted small">The preview appears once a company in your list has an address.</p>
            )}
          </div>
        </div>
      </div>
      {!!list.problems.length && <div className="or-note warn">Before sending: {list.problems.join("; ")}</div>}
      <div className="or-go">
        <label className="small or-inline or-grow">
          <input type="checkbox" checked={attach} onChange={(e) => setAttach(e.target.checked)} />
          {status?.cv_file ? (
            `Attach ${status.cv_file.name}`
          ) : (
            <>
              Attach CV (<Link to="/profile?tab=integrations">upload it in Settings</Link>)
            </>
          )}
        </label>
        <button className="btn ghost" disabled={blocked} onClick={() => run.mutate("draft")}>
          Save {ticked.length} as Gmail drafts
        </button>
        <button className="btn" disabled={blocked || !sendNow} onClick={send}>
          {status && !left ? "Daily limit reached" : `Send to ${sendNow} companies`}
        </button>
      </div>
    </Step>
  );
}
