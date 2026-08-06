import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import MarketPage from "./pages/MarketPage";
import ParamsPage from "./pages/ParamsPage";
import SentimentPage from "./pages/SentimentPage";
import SignalsPage from "./pages/SignalsPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<MarketPage />} />
        <Route path="/market" element={<MarketPage />} />
        <Route path="/sentiment" element={<SentimentPage />} />
        <Route path="/params" element={<ParamsPage />} />
        <Route path="/signals" element={<SignalsPage />} />
      </Route>
    </Routes>
  );
}

