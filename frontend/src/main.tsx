import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "@fontsource-variable/public-sans";
import "@fontsource-variable/public-sans/wght-italic.css";
import "@fontsource-variable/source-serif-4";
import "./index.css";
import App from "./App";
import { LawsProvider } from "./lib/useLaws";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <LawsProvider>
        <App />
      </LawsProvider>
    </BrowserRouter>
  </StrictMode>,
);
