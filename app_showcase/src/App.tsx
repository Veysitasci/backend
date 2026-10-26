import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import Home from './pages/Home';
import Privacy from './pages/Privacy';
import Terms from './pages/Terms';
import DeleteAccount from './pages/DeleteAccount';
import ProminentDisclosure from './pages/ProminentDisclosure';
import Support from './pages/Support';

// Scroll to top on route change
const ScrollToTop: React.FC = () => {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [pathname]);
  return null;
};

// Determine basename dynamically: if accessed under /app or /app/, set basename="/app"
const getBasename = (): string => {
  if (typeof window !== 'undefined' && window.location.pathname.startsWith('/app')) {
    return '/app';
  }
  return '/';
};

const App: React.FC = () => {
  const basename = getBasename();

  return (
    <BrowserRouter basename={basename}>
      <div className="min-h-screen flex flex-col bg-[#030712] text-slate-100 font-sans selection:bg-emerald-500/30 selection:text-emerald-200">
        <ScrollToTop />
        <Navbar />
        
        <main className="flex-1">
          <Routes>
            <Route path="/" element={<Home />} />
            
            {/* Privacy Policy */}
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/gizlilik-politikasi" element={<Privacy />} />
            <Route path="/gizlilik" element={<Privacy />} />

            {/* Terms of Service */}
            <Route path="/terms" element={<Terms />} />
            <Route path="/kullanim-kosullari" element={<Terms />} />

            {/* Account & Data Deletion */}
            <Route path="/delete-account" element={<DeleteAccount />} />
            <Route path="/hesap-silme" element={<DeleteAccount />} />
            <Route path="/delete-data" element={<DeleteAccount />} />

            {/* Prominent Disclosure */}
            <Route path="/prominent-disclosure" element={<ProminentDisclosure />} />
            <Route path="/izinler" element={<ProminentDisclosure />} />
            <Route path="/disclosure" element={<ProminentDisclosure />} />

            {/* Support */}
            <Route path="/support" element={<Support />} />
            <Route path="/destek" element={<Support />} />
            <Route path="/iletisim" element={<Support />} />

            {/* Catch-all redirect */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>

        <Footer />
      </div>
    </BrowserRouter>
  );
};

export default App;
