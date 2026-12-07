/** Small pieces the Outreach tabs share. */
import type { ReactNode } from "react";
import type { Found } from "./api";

export const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));
export const KIND: Record<Found["kind"], string> = {
  hiring: "Hiring",
  person: "Person",
  general: "General",
  other: "Other",
};
export const shortDay = (s?: string | null) =>
  s ? new Date(s).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "";

/** A numbered step of the campaign: heading on the left, its own actions on the right. */
export function Step({
  n,
  title,
  hint,
  actions,
  children,
}: {
  n: number;
  title: string;
  hint?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="card or-step" aria-label={title}>
      <header className="or-step-head">
        <span className="or-num" aria-hidden>
          {n}
        </span>
        <div className="or-grow">
          <h2>{title}</h2>
          {hint && <p>{hint}</p>}
        </div>
        {actions && <div className="row">{actions}</div>}
      </header>
      {children}
    </section>
  );
}
