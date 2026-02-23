// frontend/src/App.jsx
import React from "react";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";

import GraphAnalysis from "./components/GraphAnalysis";
import ResultsSearch from "./pages/ResultsSearch";

export default function App() {
  return (
    <Router basename="/academic/app/results">

      <div className="min-h-screen bg-slate-100 text-slate-900">
        <div className="p-4 md:p-6">

          <Routes>

            {/* Default = Results page */}
            <Route index element={<ResultsSearch />} />

            {/* Graph */}
            <Route
              path="graph"
              element={
                <GraphAnalysis
                  branch="CS"
                  year={2024}
                  semester={4}
                  facultyName="Faculty"
                />
              }
            />

            {/* fallback */}
            <Route path="*" element={<Navigate to="" replace />} />

          </Routes>

        </div>
      </div>

    </Router>
  );
}