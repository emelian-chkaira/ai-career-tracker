/** Many companies at once, in three steps. A running search or sending is shown on top. */
import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getList, getOptions, getTask, stopTask, type Status, type Task } from "./api";
import { AddressStep } from "./AddressStep";
import { errorText } from "./common";
import { EmailStep } from "./EmailStep";
import { FindStep } from "./FindStep";

const DOING: Record<Task["kind"], string> = {
  search: "Searching company websites",
  web: "Searching the web",
  check: "Checking addresses",
  boards: "Reading job adverts",
  hunter: "Asking Hunter",
  send: "Sending",
  draft: "Saving drafts",
};

export function CampaignTab({ status, onOpen }: { status?: Status; onOpen(id: number): void }) {
  const qc = useQueryClient();
  const task = useQuery({
    queryKey: ["outreach", "task"],
    queryFn: getTask,
    refetchInterval: (q) => (q.state.data?.task?.running ? 1500 : false),
  });
  const t = task.data?.task ?? null;
  const running = !!t?.running;
  const options = useQuery({ queryKey: ["outreach", "options"], queryFn: getOptions });
  const list = useQuery({
    queryKey: ["outreach", "list"],
    queryFn: getList,
    refetchInterval: running ? 4000 : false,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["outreach"] });
  const was = useRef(running);
  useEffect(() => {
    if (was.current && !running) refresh();
    was.current = running;
  });
  const error = options.error ?? list.error;
  return (
    <div className="stack">
      {t && <Progress t={t} onStop={() => stopTask().then(refresh)} />}
      {error && <div className="card err">{errorText(error)}</div>}
      {options.data && list.data ? (
        <>
          <FindStep options={options.data} last={list.data.filters} running={running} onStarted={refresh} />
          <AddressStep list={list.data} running={running} onOpen={onOpen} onChange={refresh} />
          <EmailStep list={list.data} running={running} status={status} onStarted={refresh} />
        </>
      ) : (
        !error && <div className="skel" style={{ height: 220 }} />
      )}
    </div>
  );
}

function Progress({ t, onStop }: { t: Task; onStop(): void }) {
  return (
    <div className={`card or-progress${t.running ? " live" : ""}`} role="status">
      <div className="row">
        <span className="or-grow">
          {t.running ? (
            <>
              <b>
                {DOING[t.kind]} · {t.done} of {t.total}
              </b>{" "}
              <span className="small muted">{t.current}</span>
              {t.kind === "send" && <span className="small muted"> (about a minute between e-mails)</span>}
            </>
          ) : (
            <b>{t.note || "Done."}</b>
          )}
        </span>
        {t.running && (
          <button className="btn ghost small" onClick={onStop}>
            Stop
          </button>
        )}
      </div>
      {t.running && <progress max={t.total} value={t.done} />}
      {!!t.errors.length && <div className="small or-warn-text">{t.errors.slice(-3).join(" · ")}</div>}
    </div>
  );
}
