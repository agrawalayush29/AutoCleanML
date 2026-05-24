import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Hero from './components/Hero';
import ValueSection from './components/ValueSection';
import Metrics from './components/Metrics';
import Modules from './components/Modules';
import Workflow from './components/Workflow';
import Features from './components/Features';
import Comparison from './components/Comparison';
import Customization from './components/Customization';
import Export from './components/Export';
import Footer from './components/Footer';
import Dashboard from './components/Dashboard';

const LandingPage = () => (
    <div style={{ minHeight: '100vh', background: '#0B1220', overflowX: 'hidden' }}>
        <Hero />
        <ValueSection />
        <Metrics />
        <Modules />
        <Workflow />
        <Features />
        <Comparison />
        <Customization />
        <Export />
        <Footer />
    </div>
);

const App = () => (
    <BrowserRouter>
        <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/app" element={<Dashboard />} />
        </Routes>
    </BrowserRouter>
);

export default App;
