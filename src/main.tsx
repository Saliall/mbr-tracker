import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";
import "./visual-polish.css";
import "./visual-system.css";
import "./workbench-shell.css";
import "./matrix-fill.css";
import "./final-ux.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
