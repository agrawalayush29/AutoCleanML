import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import UploadStep from './dashboard/UploadStep';
import ConfigureStep from './dashboard/ConfigureStep';
import RunStep from './dashboard/RunStep';
import ResultsStep from './dashboard/ResultsStep';
import DownloadsStep from './dashboard/DownloadsStep';

const API = 'http://localhost:8000';

const steps = [
    { key: 'upload', icon: '📂', label: 'Upload' },
    { key: 'configure', icon: '⚙️', label: 'Configure' },
    { key: 'run', icon: '🚀', label: 'Run Pipeline' },
    { key: 'results', icon: '📊', label: 'Results' },
    { key: 'downloads', icon: '📥', label: 'Downloads' },
];

const Dashboard = () => {
    const navigate = useNavigate();
    const [currentStep, setCurrentStep] = useState(0);

    // Shared state across steps
    const [jobId, setJobId] = useState(null);
    const [uploadData, setUploadData] = useState(null);   // from /pipeline/upload response
    const [config, setConfig] = useState({
        ml_task: 'auto',
        target_col: '',
        domain: 'auto',
        mode: 'balanced',
        convert_to_parquet: false,
        interactive: false,
        custom_rules: [],
    });
    const [results, setResults] = useState(null);

    const goTo = (idx) => {
        if (idx <= currentStep || (idx === currentStep + 1)) {
            setCurrentStep(idx);
        }
    };

    const unlock = (idx) => setCurrentStep(Math.max(currentStep, idx));

    return (
        <div style={styles.layout}>
            {/* Sidebar */}
            <aside style={styles.sidebar}>
                <div style={styles.logoBlock} onClick={() => navigate('/')}>
                    <div style={styles.logoMark}><span style={{ fontSize: '16px' }}>⚡</span></div>
                    <div>
                        <div style={styles.logoText}>AutoCleanML</div>
                        <div style={styles.logoSub}>Pipeline Dashboard</div>
                    </div>
                </div>

                <nav style={styles.nav}>
                    {steps.map((s, i) => {
                        const isActive = i === currentStep;
                        const isReachable = i <= currentStep + 1;
                        const isDone = i < currentStep;
                        return (
                            <div
                                key={s.key}
                                onClick={() => isReachable && goTo(i)}
                                style={{
                                    ...styles.navItem,
                                    ...(isActive ? styles.navActive : {}),
                                    ...(isDone ? styles.navDone : {}),
                                    ...(!isReachable ? styles.navDisabled : {}),
                                    cursor: isReachable ? 'pointer' : 'default',
                                }}
                            >
                                <span style={styles.navIcon}>{isDone ? '✓' : s.icon}</span>
                                <span style={styles.navLabel}>{s.label}</span>
                                {isActive && <div style={styles.navIndicator} />}
                            </div>
                        );
                    })}
                </nav>

                {jobId && (
                    <div style={styles.jobBadge}>
                        <span style={styles.jobDot} />
                        Job: {jobId}
                    </div>
                )}

                <div style={styles.backBtn} onClick={() => navigate('/')}>
                    ← Back to Home
                </div>
            </aside>

            {/* Main content */}
            <main style={styles.main}>
                {currentStep === 0 && (
                    <UploadStep
                        api={API}
                        onUploadComplete={(data) => {
                            setJobId(data.job_id);
                            setUploadData(data);
                            unlock(1);
                            setCurrentStep(1);
                        }}
                    />
                )}
                {currentStep === 1 && (
                    <ConfigureStep
                        uploadData={uploadData}
                        config={config}
                        setConfig={setConfig}
                        api={API}
                        onNext={() => {
                            unlock(2);
                            setCurrentStep(2);
                        }}
                    />
                )}
                {currentStep === 2 && (
                    <RunStep
                        api={API}
                        jobId={jobId}
                        config={config}
                        onComplete={(res) => {
                            setResults(res);
                            unlock(4);
                            setCurrentStep(3);
                        }}
                    />
                )}
                {currentStep === 3 && (
                    <ResultsStep
                        results={results}
                        onNext={() => setCurrentStep(4)}
                    />
                )}
                {currentStep === 4 && (
                    <DownloadsStep
                        api={API}
                        jobId={jobId}
                    />
                )}
            </main>
        </div>
    );
};

const styles = {
    layout: {
        display: 'flex',
        minHeight: '100vh',
        background: '#0B1220',
        fontFamily: "'Inter', sans-serif",
    },
    sidebar: {
        width: '260px',
        background: 'linear-gradient(180deg, #0f1a2e, #0a1020)',
        borderRight: '1px solid rgba(255,255,255,0.05)',
        padding: '28px 20px',
        display: 'flex',
        flexDirection: 'column',
        flexShrink: 0,
        position: 'sticky',
        top: 0,
        height: '100vh',
        overflowY: 'auto',
    },
    logoBlock: {
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        marginBottom: '40px',
        cursor: 'pointer',
    },
    logoMark: {
        width: '36px',
        height: '36px',
        borderRadius: '10px',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        boxShadow: '0 4px 16px rgba(99,102,241,0.25)',
    },
    logoText: {
        fontSize: '16px',
        fontWeight: 800,
        color: '#ffffff',
        letterSpacing: '-0.5px',
    },
    logoSub: {
        fontSize: '11px',
        color: 'rgba(255,255,255,0.35)',
        fontWeight: 500,
    },
    nav: {
        display: 'flex',
        flexDirection: 'column',
        gap: '4px',
        flex: 1,
    },
    navItem: {
        position: 'relative',
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        padding: '12px 16px',
        borderRadius: '12px',
        transition: 'all 0.2s',
        color: 'rgba(255,255,255,0.45)',
        fontSize: '14px',
        fontWeight: 500,
    },
    navActive: {
        background: 'rgba(99,102,241,0.1)',
        color: '#a5b4fc',
        fontWeight: 600,
    },
    navDone: {
        color: '#4ade80',
    },
    navDisabled: {
        opacity: 0.3,
    },
    navIcon: {
        fontSize: '16px',
        width: '24px',
        textAlign: 'center',
    },
    navLabel: {
        whiteSpace: 'nowrap',
    },
    navIndicator: {
        position: 'absolute',
        left: 0,
        top: '25%',
        bottom: '25%',
        width: '3px',
        borderRadius: '2px',
        background: '#6366f1',
    },
    jobBadge: {
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        padding: '10px 14px',
        borderRadius: '10px',
        background: 'rgba(99,102,241,0.08)',
        border: '1px solid rgba(99,102,241,0.15)',
        fontSize: '12px',
        fontWeight: 600,
        color: '#a5b4fc',
        marginTop: 'auto',
        marginBottom: '12px',
    },
    jobDot: {
        width: '6px',
        height: '6px',
        borderRadius: '50%',
        background: '#6366f1',
        boxShadow: '0 0 6px rgba(99,102,241,0.5)',
    },
    backBtn: {
        fontSize: '13px',
        color: 'rgba(255,255,255,0.3)',
        cursor: 'pointer',
        padding: '8px 0',
        textAlign: 'center',
    },
    main: {
        flex: 1,
        padding: '40px 48px',
        overflowY: 'auto',
        maxHeight: '100vh',
    },
};

export default Dashboard;
