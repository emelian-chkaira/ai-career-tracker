import { Component, type ReactNode } from "react";

/** One page that breaks shows a message instead of taking the whole app down. Give it a `key` that changes with the
 * address, so moving to another page clears the error. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  componentDidCatch(error: Error) {
    console.error(error);
  }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="notice err" role="alert">
        <b>This page could not be shown.</b> The rest of the app still works.{" "}
        <button type="button" className="btn ghost small" onClick={() => window.location.reload()}>
          Reload
        </button>
      </div>
    );
  }
}
