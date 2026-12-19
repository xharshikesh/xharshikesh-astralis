import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import { Backdrop, ThemeSwitcher, applyTheme, readTheme } from "./theme.jsx";
import "./index.css";

applyTheme(readTheme()); // before first paint, so there is no flash of the wrong theme

createRoot(document.getElementById("root")).render(
  <>
    <Backdrop />
    <div className="app-layer">
      <div className="shell">
        <App />
      </div>
    </div>
    <ThemeSwitcher />
  </>,
);
