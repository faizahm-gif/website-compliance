import { Component, type ReactNode } from "react";
import Message from "./Message";

/** Shows a message in place of a page that crashed, instead of leaving the screen blank. */
export default class ErrorBoundary extends Component<{ children: ReactNode }, { crashed: boolean }> {
  state = { crashed: false };

  static getDerivedStateFromError() {
    return { crashed: true };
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
