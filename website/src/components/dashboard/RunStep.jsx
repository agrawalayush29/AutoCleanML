import React, { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';

const STAGES = [
    { num: 1, name: 'DATA PROFILER', icon: '📊' },
    { num: 2, name: 'SEMANTIC ANALYZER', icon: '🧠' },
    { num: 3, name: 'INTELLIGENT DECISION', icon: '⚡' },
    { num: 4, name: 'TRANSFORMATION', icon: '🔧' },
    { num: 5, name: 'VALIDATION & OUTPUT', icon: '✅' },
    { num: 6, name: 'FEEDBACK & LEARNING', icon: '🔄' },
    { num: 7, name: 'REPORTING & EXPORT', icon: '📝' },
];

const RunStep = ({ api, jobId, config, onComplete }) => {
    const [status, setStatus] = useState('idle');   // idle → starting → running → done → failed
    const [stageNum, setStageNum] = useState(0);
    const [progressPct, setProgressPct] = useState(0);
    const [logs, setLogs] = useState([]);
    const [logOffset, setLogOffset] = useState(0);
    const [error, setError] = useState(null);
    const logEndRef = useRef(null);
    const pollRef = useRef(null);

    const startPipeline = async () => {
        setStatus('starting');
        setLogs([]);
        setLogOffset(0);
        setError(null);

        try {
            const form = new FormData();
            form.append('ml_task', config.ml_task);
            form.append('target_col', config.target_col || '');
            form.append('domain', config.domain || '');
            form.append('mode', config.mode);
            form.append('convert_to_parquet', config.convert_to_parquet);
            form.append('interactive', config.interactive);

            const res = await fetch(`${api}/pipeline/start/${jobId}`, {
                method: 'POST',
                body: form,
            });
            if (!res.ok) throw new Error(await res.text());

            setStatus('running');
            startPolling();
        } catch (e) {
            setStatus('failed');
            setError(e.message);
        }
    };

    const startPolling = () => {
        let offset = 0;
        pollRef.current = setInterval(async () => {
            try {
                const res = await fetch(`${api}/pipeline/status/${jobId}?log_offset=${offset}`);
                const data = await res.json();

                if (data.logs?.length > 0) {
                    setLogs(prev => [...prev, ...data.logs]);
                    offset = data.log_offset;
                    setLogOffset(offset);
                }
                setStageNum(data.stage_num || 0);
                setProgressPct(data.progress_pct || 0);

                if (data.status === 'done') {
                    clearInterval(pollRef.current);
                    setStatus('done');
                    setProgressPct(100);
                    // Fetch full results
                    const resResult = await fetch(`${api}/pipeline/results/${jobId}`);
                    const resultData = await resResult.json();
                    setTimeout(() => onComplete(resultData), 1000);
                } else if (data.status === 'failed') {
                    clearInterval(pollRef.current);
                    setStatus('failed');
                    setError(data.error);
                }
            } catch (e) {
                // continue polling
            }
        }, 800);
    };

    useEffect(() => {
        return () => { if (pollRef.current) clearInterval(pollRef.current); };
    }, []);

    useEffect(() => {
        logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [logs]);

    return (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <h1 style={styles.title}>Run Pipeline</h1>
            <p style={styles.subtitle}>
                {status === 'idle' && 'Ready to start the 7-stage cleaning pipeline.'}
                {status === 'starting' && 'Initializing pipeline...'}
                {status === 'running' && `Stage ${stageNum}/7 — Processing...`}
                {status === 'done' && '✓ Pipeline completed successfully!'}
                {status === 'failed' && '✗ Pipeline failed.'}
            </p>

            {/* Stage indicators */}
            <div style={styles.stageRow}>
                {STAGES.map((s) => {
                    const isActive = s.num === stageNum;
                    const isDone = s.num < stageNum || status === 'done';
                    return (
                        <div key={s.num} style={{
                            ...styles.stageCard,
                            ...(isActive ? styles.stageActive : {}),
                            ...(isDone ? styles.stageDone : {}),
                        }}>
                            <span style={styles.stageIcon}>{isDone ? '✓' : s.icon}</span>
                            <span style={styles.stageLabel}>{s.num}</span>
                        </div>
                    );
                })}
            </div>

            {/* Progress bar */}
            <div style={styles.progressTrack}>
                <motion.div
                    animate={{ width: `${progressPct}%` }}
                    transition={{ duration: 0.5, ease: 'easeOut' }}
                    style={styles.progressFill}
                />
            </div>
            <div style={styles.progressLabel}>{progressPct}% Complete</div>

            {/* Start button */}
            {status === 'idle' && (
                <motion.button
                    whileHover={{ scale: 1.03 }}
                    whileTap={{ scale: 0.97 }}
                    onClick={startPipeline}
                    style={styles.startBtn}
                >
                    🚀 Start Pipeline
                </motion.button>
            )}

            {/* Live log terminal */}
            {logs.length > 0 && (
                <div style={styles.terminal}>
                    <div style={styles.termHeader}>
                        <div style={styles.termDots}>
                            <span style={{ ...styles.dot, background: '#ff5f56' }} />
                            <span style={{ ...styles.dot, background: '#ffbd2e' }} />
                            <span style={{ ...styles.dot, background: '#27c93f' }} />
                        </div>
                        <span style={styles.termTitle}>Pipeline Output</span>
                    </div>
                    <div style={styles.termBody}>
                        {logs.map((line, i) => (
                            <div key={i} style={{
                                ...styles.logLine,
                                ...(line.includes('[') && line.includes('/7]') ? styles.logStage : {}),
                                ...(line.includes('ERROR') || line.includes('WARN') ? styles.logWarn : {}),
                            }}>
                                {line}
                            </div>
                        ))}
                        <div ref={logEndRef} />
                    </div>
                </div>
            )}

            {/* Error display */}
            {error && (
                <div style={styles.error}>
                    <strong>Error:</strong> {error}
                </div>
            )}
        </motion.div>
    );
};

const styles = {
    title: {
        fontSize: '32px', fontWeight: 800, color: '#ffffff',
        marginBottom: '8px', letterSpacing: '-1px',
    },
    subtitle: {
        fontSize: '16px', color: 'rgba(255,255,255,0.45)',
        marginBottom: '28px', lineHeight: 1.6,
    },
    stageRow: {
        display: 'flex', gap: '8px', marginBottom: '20px', flexWrap: 'wrap',
    },
    stageCard: {
        display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '4px',
        padding: '12px 16px', borderRadius: '12px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        minWidth: '60px', transition: 'all 0.3s',
    },
    stageActive: {
        background: 'rgba(99,102,241,0.12)',
        borderColor: 'rgba(99,102,241,0.3)',
        boxShadow: '0 0 20px rgba(99,102,241,0.15)',
    },
    stageDone: {
        background: 'rgba(74,222,128,0.08)',
        borderColor: 'rgba(74,222,128,0.2)',
    },
    stageIcon: { fontSize: '18px' },
    stageLabel: {
        fontSize: '11px', fontWeight: 700, color: 'rgba(255,255,255,0.4)',
    },
    progressTrack: {
        height: '6px', borderRadius: '3px',
        background: 'rgba(255,255,255,0.05)',
        marginBottom: '8px', overflow: 'hidden',
    },
    progressFill: {
        height: '100%', borderRadius: '3px',
        background: 'linear-gradient(90deg, #6366f1, #8b5cf6)',
        boxShadow: '0 0 12px rgba(99,102,241,0.3)',
    },
    progressLabel: {
        fontSize: '12px', fontWeight: 600, color: 'rgba(255,255,255,0.35)',
        marginBottom: '24px',
    },
    startBtn: {
        padding: '18px 48px', borderRadius: '14px', border: 'none',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        color: '#fff', fontSize: '18px', fontWeight: 700,
        cursor: 'pointer', fontFamily: 'Inter, sans-serif',
        boxShadow: '0 4px 24px rgba(99,102,241,0.3)',
        marginBottom: '32px',
    },
    terminal: {
        borderRadius: '14px', border: '1px solid rgba(255,255,255,0.06)',
        overflow: 'hidden', marginTop: '24px',
    },
    termHeader: {
        display: 'flex', alignItems: 'center', gap: '12px',
        padding: '10px 16px',
        background: 'rgba(255,255,255,0.04)',
        borderBottom: '1px solid rgba(255,255,255,0.04)',
    },
    termDots: { display: 'flex', gap: '6px' },
    dot: {
        width: '10px', height: '10px', borderRadius: '50%',
        display: 'inline-block',
    },
    termTitle: {
        fontSize: '12px', fontWeight: 600, color: 'rgba(255,255,255,0.35)',
    },
    termBody: {
        padding: '16px', maxHeight: '400px', overflowY: 'auto',
        background: 'rgba(0,0,0,0.3)',
        fontFamily: "'Courier New', monospace",
        fontSize: '12px', lineHeight: 1.8,
    },
    logLine: { color: 'rgba(255,255,255,0.5)', whiteSpace: 'pre-wrap' },
    logStage: { color: '#a5b4fc', fontWeight: 700 },
    logWarn: { color: '#ffbd2e' },
    error: {
        marginTop: '20px', padding: '16px 20px', borderRadius: '12px',
        background: 'rgba(255,64,96,0.08)',
        border: '1px solid rgba(255,64,96,0.2)',
        color: '#ff6b6b', fontSize: '13px', lineHeight: 1.6,
        whiteSpace: 'pre-wrap', maxHeight: '300px', overflowY: 'auto',
    },
};

export default RunStep;
