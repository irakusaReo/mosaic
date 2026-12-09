import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = { children: ReactNode; resetKey?: string };
type State = { error: Error | null };

/** Catches render errors in a screen so the shell (banner, nav) stays usable. */
export class ErrorBoundary extends Component<Props, State> {
  override state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Screen failed to render", error, info.componentStack);
  }

  override componentDidUpdate(prev: Props) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }

  override render() {
    if (!this.state.error) return this.props.children;
    return (
      <section className="page" role="alert" aria-labelledby="error-title">
        <h1 id="error-title">Something went wrong on this screen</h1>
        <p className="lede">The rest of the demo still works. You can try this screen again.</p>
        <button type="button" className="button button--primary" onClick={() => {
          this.setState({ error: null });
        }}>
          Try again
        </button>
      </section>
    );
  }
}
