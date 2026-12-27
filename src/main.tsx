import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";
import {NativeReplay,nativeReplayStart} from "./NativeReplay";
import "./visual-polish.css";
import "./visual-system.css";
import "./workbench-shell.css";
import "./matrix-fill.css";
import "./final-ux.css";

import "./feltarc/system.css";

const replay=nativeReplayStart();
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {replay?<NativeReplay start={replay}/>:<App />}
  </StrictMode>
);
import "./feltarc/shell.css";
import "./feltarc/analytics.css";
import "./feltarc/labs.css";
import "./feltarc/strategy.css";
import "./feltarc/tables.css";
