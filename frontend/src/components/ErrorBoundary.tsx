import { Component, type ReactNode } from "react";
import Message from "./Message";

/** Shows a message in place of a page that crashed, instead of leaving the screen blank. */
export default class ErrorBoundary extends Component<{ path: string; children: ReactNode }, { crashed: boolean }> {
  state = { crashed: false };

  static getDerivedStateFromError() {
    return { crashed: true };
  }

  // Recover on the next page. A `key` would do that too, but it rebuilds every page and loses keyboard focus.
  componentDidUpdate(previous: { path: string }) {
    if (this.state.crashed && previous.path !== this.props.path) this.setState({ crashed: false });
  }

  render() {
    if (!this.state.crashed) return this.props.children;
    return (
      <Message title="This page stopped working">
        <p>Reload the page to try again. Your scans are not affected.</p>
      </Message>
    );
  }
}
