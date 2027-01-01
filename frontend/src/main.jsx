import { createRoot } from "react-dom/client";
// Polices embarquées dans l'application (pas d'appel à un site externe)
import "@fontsource/manrope/500.css";
import "@fontsource/manrope/600.css";
import "@fontsource/manrope/700.css";
import "@fontsource/manrope/800.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/700.css";
import App from "./App";
import "./styles.css";

createRoot(document.getElementById("racine")).render(<App />);
