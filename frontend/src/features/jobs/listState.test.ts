import { beforeEach, describe, expect, it } from "vitest";
import { readPosition, saveFilters, savedFilters, savePosition, viewKey } from "./listState";

beforeEach(() => sessionStorage.clear());

describe("remembered filters", () => {
  it("are shared by Jobs and Internships, except the level", () => {
    saveFilters("country=NL&job_type=senior&days=7&page=3", false);
    expect(savedFilters(false)).toBe("country=NL&days=7&job_type=senior");
    expect(savedFilters(true)).toBe("country=NL&days=7");
  });
  it("stay cleared once cleared", () => {
    saveFilters("country=NL", false);
    saveFilters("", false);
    expect(savedFilters(false)).toBe("");
  });
});

describe("remembered place in the list", () => {
  it("belongs to one list and one search", () => {
    const view = viewKey("country=NL&page=2", true);
    savePosition("jobs", view, { top: 900 });
    savePosition("jobs", view, { open: 7 });
    expect(readPosition("jobs", viewKey("country=NL", true))).toMatchObject({ top: 900, open: 7 });
    expect(readPosition("jobs", viewKey("country=DE", true))).toBeNull();
    expect(readPosition("internships", view)).toBeNull();
  });
});
