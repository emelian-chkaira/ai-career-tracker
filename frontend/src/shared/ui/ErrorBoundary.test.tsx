import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "./ErrorBoundary";

const Broken = () => {
  throw new Error("boom");
};

describe("ErrorBoundary", () => {
  it("shows a message instead of a blank screen, and clears when the key changes", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => {});
    const { rerender } = render(
      <ErrorBoundary key="/a">
        <Broken />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert").textContent).toContain("This page could not be shown");
    rerender(
      <ErrorBoundary key="/b">
        <p>Fine</p>
      </ErrorBoundary>,
    );
    expect(screen.queryByRole("alert")).toBeNull();
    quiet.mockRestore();
  });
});
