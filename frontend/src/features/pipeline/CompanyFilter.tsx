import { useState } from "react";
import { Pill } from "@/features/jobs/FilterPills";
import type { PipeCompany } from "./pipeline";

export function CompanyFilter({
  companies,
  selected,
  onChange,
}: {
  companies: PipeCompany[];
  selected: string[];
  onChange(v: string[]): void;
}) {
  const [find, setFind] = useState("");
  const q = find.trim().toLowerCase();
  const list = companies.filter((c) => !q || c.name.toLowerCase().includes(q));
  const value = selected.length ? selected[0] + (selected.length > 1 ? ` +${selected.length - 1}` : "") : undefined;
  return (
    <Pill name="Company" value={value} on={!!selected.length}>
      <input
        type="search"
        className="pill-find"
        placeholder="Find a company"
        aria-label="Find a company"
        value={find}
        onChange={(e) => setFind(e.target.value)}
      />
      <div className="pill-scroll">
        {list.map((c) => (
          <label key={c.name} className="pill-opt">
            <input
              type="checkbox"
              checked={selected.includes(c.name)}
              onChange={() =>
                onChange(selected.includes(c.name) ? selected.filter((x) => x !== c.name) : [...selected, c.name])
              }
            />
            <span>
              {c.name} <small>{c.jobs} in your pipeline</small>
            </span>
          </label>
        ))}
        {!list.length && (
          <div className="small muted" style={{ padding: "8px 10px" }}>
            No company matches.
          </div>
        )}
      </div>
      {!!selected.length && (
        <button type="button" className="linkbtn" data-close="" onClick={() => onChange([])}>
          All companies
        </button>
      )}
    </Pill>
  );
}
