import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { companiesOf, filterPipeline, type PipeJob } from "./pipeline";
import { PipelineCard } from "./PipelineCard";

const job = (id: number, company: string, title: string, subject?: string) => ({ id, title, stage: "applied", company: { name: company },
  emails: subject ? [{ id: id * 10, subject, category: "interview_invite", status: "new", link: "#" }, { id: id * 10 + 1, subject: "older", category: "application_received", status: "new", link: "#" }] : [] }) as unknown as PipeJob;
const items = [job(1, "Adyen", "Backend Developer"), job(2, "Booking", "Data Engineer", "Interview next week"), job(3, "Booking", "Analyst")];

describe("pipeline filters", () => {
  it("counts companies, most applications first", () => {
    expect(companiesOf(items)).toEqual([{ name: "Booking", jobs: 2 }, { name: "Adyen", jobs: 1 }]);
  });
  it("filters by company and by text, including e-mail subjects", () => {
    expect(filterPipeline(items, ["Adyen"], "").map((j) => j.id)).toEqual([1]);
    expect(filterPipeline(items, [], "interview").map((j) => j.id)).toEqual([2]);
    expect(filterPipeline(items, ["Adyen"], "data")).toEqual([]);
    expect(filterPipeline(items, [], "")).toHaveLength(3);
  });
});

describe("pipeline card", () => {
  it("shows the latest e-mail and opens the reader", () => {
    const onMail = vi.fn();
    render(<PipelineCard job={items[1]} stages={["applied"]} onOpen={() => {}} onMail={onMail} onMove={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Read e-mail: Interview next week" }));
    expect(onMail).toHaveBeenCalled();
    expect(screen.getByText(/1 more/)).toBeTruthy();
  });
});
