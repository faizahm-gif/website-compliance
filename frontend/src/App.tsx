import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import NewScan from "./pages/NewScan";
import ScanProgress from "./pages/ScanProgress";
import Report from "./pages/Report";
import History from "./pages/History";
import Library from "./pages/Library";
import NotFound from "./pages/NotFound";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<NewScan />} />
        <Route path="scans" element={<History />} />
        <Route path="scans/:id" element={<ScanProgress />} />
        <Route path="scans/:id/report" element={<Report />} />
        <Route path="laws" element={<Library />} />
        <Route path="laws/:lawId" element={<Library />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
