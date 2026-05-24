import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import BusinessRulesPanel from './BusinessRulesPanel';

const ConfigureStep = ({ uploadData, config, setConfig, api, onNext }) => {
    const [domains, setDomains] = useState([]);

    useEffect(() => {
        fetch(`${api}/domains`)
            .then(r => r.json())
            .then(d => setDomains(d.domains || []))
            .catch(() => { });
    }, [api]);

    const update = (key, val) => setConfig(prev => ({ ...prev, [key]: val }));

    if (!uploadData) return null;

    const fileSizeMB = (uploadData.file_size / (1024 * 1024)).toFixed(1);
    const fileSizeGB = (uploadData.file_size / (1024 * 1024 * 1024)).toFixed(2);
    const sizeLabel = parseFloat(fileSizeGB) >= 1 ? `${fileSizeGB} GB` : `${fileSizeMB} MB`;

    return (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <h1 style={styles.title}>Configure Pipeline</h1>
            <p style={styles.subtitle}>Set your preferences before running the cleaning pipeline.</p>

            {/* File summary card */}
            <div style={styles.fileCard}>
                <div style={styles.fileIcon}>📄</div>
                <div style={styles.fileInfo}>
                    <div style={styles.fileName}>{uploadData.filename}</div>
                    <div style={styles.fileMeta}>
                        ~{uploadData.est_rows?.toLocaleString()} rows · {uploadData.columns?.length} columns · {sizeLabel}
                    </div>
                </div>
            </div>

            {/* Config form */}
            <div style={styles.grid}>
                {/* ML Task */}
                <div style={styles.field}>
                    <label style={styles.label}>ML Task</label>
                    <select
                        value={config.ml_task}
                        onChange={e => update('ml_task', e.target.value)}
                        style={styles.select}
                    >
                        <option value="auto">🤖 Auto Detect</option>
                        <option value="classification">📊 Classification</option>
                        <option value="regression">📈 Regression</option>
                        <option value="clustering">🔮 Clustering</option>
                    </select>
                    <span style={styles.hint}>Auto analyzes your data to determine the task type</span>
                </div>

                {/* Target Column */}
                <div style={styles.field}>
                    <label style={styles.label}>Target Column</label>
                    <select
                        value={config.target_col}
                        onChange={e => update('target_col', e.target.value)}
                        style={styles.select}
                    >
                        <option value="">🎯 Auto Detect</option>
                        {uploadData.columns?.map(col => (
                            <option key={col} value={col}>{col}</option>
                        ))}
                    </select>
                    <span style={styles.hint}>Leave as auto to let AutoCleanML identify the target</span>
                </div>

                {/* Domain */}
                <div style={styles.field}>
                    <label style={styles.label}>Domain</label>
                    <select
                        value={config.domain}
                        onChange={e => update('domain', e.target.value)}
                        style={styles.select}
                    >
                        <option value="auto">🤖 Auto Detect</option>
                        {domains.map(d => (
                            <option key={d.key} value={d.key}>{d.icon} {d.display_name}</option>
                        ))}
                    </select>
                    <span style={styles.hint}>Domain rules add industry-specific validation constraints</span>
                </div>

                {/* Mode */}
                <div style={styles.field}>
                    <label style={styles.label}>Processing Mode</label>
                    <div style={styles.modeRow}>
                        {['fast', 'balanced', 'thorough'].map(m => (
                            <div
                                key={m}
                                onClick={() => update('mode', m)}
                                style={{
                                    ...styles.modeCard,
                                    ...(config.mode === m ? styles.modeCardActive : {}),
                                }}
                            >
                                <span style={styles.modeIcon}>
                                    {m === 'fast' ? '⚡' : m === 'balanced' ? '⚖️' : '🔬'}
                                </span>
                                <span style={styles.modeLabel}>{m.charAt(0).toUpperCase() + m.slice(1)}</span>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Toggles */}
                <div style={styles.field}>
                    <label style={styles.label}>Options</label>
                    <div style={styles.toggleGroup}>
                        <div
                            style={styles.toggle}
                            onClick={() => update('convert_to_parquet', !config.convert_to_parquet)}
                        >
                            <div style={{
                                ...styles.toggleSwitch,
                                ...(config.convert_to_parquet ? styles.toggleOn : {}),
                            }}>
                                <div style={{
                                    ...styles.toggleKnob,
                                    ...(config.convert_to_parquet ? styles.toggleKnobOn : {}),
                                }} />
                            </div>
                            <span style={styles.toggleLabel}>Convert to Parquet (10-30× faster reads)</span>
                        </div>
                        <div
                            style={styles.toggle}
                            onClick={() => update('interactive', !config.interactive)}
                        >
                            <div style={{
                                ...styles.toggleSwitch,
                                ...(config.interactive ? styles.toggleOn : {}),
                            }}>
                                <div style={{
                                    ...styles.toggleKnob,
                                    ...(config.interactive ? styles.toggleKnobOn : {}),
                                }} />
                            </div>
                            <span style={styles.toggleLabel}>Feedback-Driven Mode (interactive at each step)</span>
                        </div>
                    </div>
                </div>
            </div>

            {/* Business Rules Panel */}
            <BusinessRulesPanel domain={config.domain} api={api} />

            {/* Column Preview */}
            <div style={styles.colSection}>
                <h3 style={styles.colTitle}>Column Preview</h3>
                <div style={styles.colGrid}>
                    {uploadData.columns?.map((col) => {
                        const stat = uploadData.col_stats?.[col] || {};
                        return (
                            <div key={col} style={styles.colCard}>
                                <div style={styles.colName}>{col}</div>
                                <div style={styles.colMeta}>
                                    <span style={styles.colType}>{stat.dtype}</span>
                                    <span style={styles.colNull}>
                                        {stat.null_pct > 0 ? `${stat.null_pct}% null` : '✓'}
                                    </span>
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>

            {/* Next button */}
            <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={onNext}
                style={styles.nextBtn}
            >
                Run Pipeline →
            </motion.button>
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
        marginBottom: '32px', lineHeight: 1.6,
    },
    fileCard: {
        display: 'flex', alignItems: 'center', gap: '16px',
        padding: '18px 22px', borderRadius: '14px',
        background: 'rgba(74,222,128,0.06)',
        border: '1px solid rgba(74,222,128,0.15)',
        marginBottom: '32px',
    },
    fileIcon: { fontSize: '28px' },
    fileInfo: {},
    fileName: {
        fontSize: '16px', fontWeight: 700, color: '#ffffff',
    },
    fileMeta: {
        fontSize: '13px', color: 'rgba(255,255,255,0.45)', marginTop: '2px',
    },
    grid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
        gap: '24px',
        marginBottom: '36px',
    },
    field: {},
    label: {
        display: 'block', fontSize: '13px', fontWeight: 700,
        color: '#a5b4fc', letterSpacing: '0.5px', textTransform: 'uppercase',
        marginBottom: '10px',
    },
    select: {
        width: '100%', padding: '14px 16px', borderRadius: '12px',
        border: '1px solid rgba(255,255,255,0.08)',
        background: '#131c30', color: '#ffffff',
        fontSize: '14px', fontFamily: 'Inter, sans-serif', outline: 'none',
        cursor: 'pointer', colorScheme: 'dark',
    },
    hint: {
        display: 'block', fontSize: '12px', color: 'rgba(255,255,255,0.25)',
        marginTop: '6px',
    },
    modeRow: { display: 'flex', gap: '10px' },
    modeCard: {
        flex: 1, display: 'flex', flexDirection: 'column',
        alignItems: 'center', gap: '6px', padding: '16px 12px',
        borderRadius: '12px', border: '1px solid rgba(255,255,255,0.06)',
        background: 'rgba(255,255,255,0.02)', cursor: 'pointer',
        transition: 'all 0.2s',
    },
    modeCardActive: {
        background: 'rgba(99,102,241,0.1)',
        borderColor: 'rgba(99,102,241,0.3)',
    },
    modeIcon: { fontSize: '20px' },
    modeLabel: {
        fontSize: '12px', fontWeight: 600, color: 'rgba(255,255,255,0.7)',
        textTransform: 'capitalize',
    },
    toggleGroup: {
        display: 'flex', flexDirection: 'column', gap: '14px',
    },
    toggle: {
        display: 'flex', alignItems: 'center', gap: '14px', cursor: 'pointer',
    },
    toggleSwitch: {
        width: '44px', height: '24px', borderRadius: '12px',
        background: 'rgba(255,255,255,0.08)', position: 'relative',
        transition: 'all 0.3s', flexShrink: 0,
    },
    toggleOn: {
        background: 'rgba(99,102,241,0.5)',
    },
    toggleKnob: {
        width: '18px', height: '18px', borderRadius: '50%',
        background: 'rgba(255,255,255,0.5)', position: 'absolute',
        top: '3px', left: '3px', transition: 'all 0.3s',
    },
    toggleKnobOn: {
        left: '23px', background: '#a5b4fc',
    },
    toggleLabel: {
        fontSize: '14px', color: 'rgba(255,255,255,0.6)', fontWeight: 500,
    },
    colSection: { marginBottom: '36px' },
    colTitle: {
        fontSize: '16px', fontWeight: 700, color: '#ffffff', marginBottom: '16px',
    },
    colGrid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))',
        gap: '10px',
    },
    colCard: {
        padding: '12px 14px', borderRadius: '10px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
    },
    colName: {
        fontSize: '13px', fontWeight: 600, color: '#ffffff', marginBottom: '4px',
        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
    },
    colMeta: {
        display: 'flex', justifyContent: 'space-between',
        fontSize: '11px', color: 'rgba(255,255,255,0.3)',
    },
    colType: {},
    colNull: {
        color: 'rgba(255,255,255,0.25)',
    },
    nextBtn: {
        display: 'inline-flex', alignItems: 'center', gap: '8px',
        padding: '16px 40px', borderRadius: '14px', border: 'none',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        color: '#fff', fontSize: '16px', fontWeight: 700,
        cursor: 'pointer', fontFamily: 'Inter, sans-serif',
        boxShadow: '0 4px 24px rgba(99,102,241,0.3)',
    },
};

export default ConfigureStep;
