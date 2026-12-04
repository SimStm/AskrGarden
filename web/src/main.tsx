import { Tooltip } from "radix-ui";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@xyflow/react/dist/style.css";
import "./styles.css";
import App from "./App";
import { FileDialogHost } from "./components/FileDialog";
import { SaveDialogHost } from "./components/SaveDialog";
import { AskHost, Toaster } from "./ui";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Tooltip.Provider delayDuration={350} skipDelayDuration={200}>
      <App />
      <FileDialogHost />
      <SaveDialogHost />
      <AskHost />
      <Toaster />
    </Tooltip.Provider>
  </StrictMode>,
);
