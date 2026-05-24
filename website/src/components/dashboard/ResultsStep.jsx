import React from 'react';
import { motion } from 'framer-motion';

const ResultsStep = ({ results, onNext }) => {
    if (!results || !results.result) {
        return (
            <div style={{ color: 'rgba(255,255,255,0.5)', padding: '60px', textAlign: 'center' }}>
                No results yet. Run the pipeline first.
            </div>
        );
    }

    const r = results.result;
    const shapeBefore = r.shape_before || [0, 0];
    const shapeAfter = r.shape_after || [0, 0];
    const qualityScore = r.quality_score || 0;
    const ops = r.operations || 0;
    const opLog = r.operation_log || [];

    const rowsBefore = typeof shapeBefore === 'string' ? shapeBefore : `${shapeBefore[0]?.toLocaleString()} × ${shapeBefore[1]}`;
    const rowsAfter = typeof shapeAfter === 'string' ? shapeAfter : `${shapeAfter[0]?.toLocaleString()} × ${shapeAfter[1]}`;

    // Quality score color
    const scoreColor = qualityScore >= 80 ? '#4ade80' : qualityScore >= 60 ? '#ffbd2e' : '#ff6b6b';

    // Quality report dimensions
    const dimensions = r.quality_report?.quality?.dimensions || {};

    return (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <h1 style={styles.title}>Pipeline Results</h1>
            <p style={styles.subtitle}>Your dataset has been cleaned and validated.</p>

            {/* Metric cards */}
            <div style={styles.metricsGrid}>
                <div style={{ ...styles.metricCard, borderTopColor: scoreColor }}>
                    <div style={{ ...styles.metricValue, color: scoreColor }}>{qualityScore.toFixed(1)}</div>
                    <div style={styles.metricLabel}>Quality Score</div>
                    <div style={styles.metricSub}>out of 100</div>
                </div>
                <div style={{ ...styles.metricCard, borderTopColor: '#6366f1' }}>
                    <div style={{ ...styles.metricValue, color: '#a5b4fc' }}>{ops}</div>
                    <div style={styles.metricLabel}>Operations</div>
                    <div style={styles.metricSub}>applied</div>
                </div>
                <div style={{ ...styles.metricCard, borderTopColor: '#3b82f6' }}>
                    <div style={{ ...styles.metricValue, color: '#93c5fd', fontSize: '20px' }}>{rowsBefore}</div>
                    <div style={styles.metricLabel}>Before</div>
                    <div style={styles.metricSub}>rows × cols</div>
                </div>
                <div style={{ ...styles.metricCard, borderTopColor: '#4ade80' }}>
                    <div style={{ ...styles.metricValue, color: '#86efac', fontSize: '20px' }}>{rowsAfter}</div>
                    <div style={styles.metricLabel}>After</div>
                    <div style={styles.metricSub}>rows × cols</div>
                </div>
            </div>

            {/* Quality dimensions */}
            {Object.keys(dimensions).length > 0 && (
                <div style={styles.section}>
                    <h3 style={styles.sectionTitle}>Quality Dimensions</h3>
                    <div style={styles.dimGrid}>
                        {Object.entries(dimensions).map(([dim, score]) => {
                            const pct = typeof score === 'number' ? score : 0;
                            const color = pct >= 80 ? '#4ade80' : pct >= 60 ? '#ffbd2e' : '#ff6b6b';
                            return (
                                <div key={dim} style={styles.dimRow}>
                                    <div style={styles.dimLabel}>{dim}</div>
                                    <div style={styles.dimTrack}>
                                        <motion.div
                                            initial={{ width: 0 }}
                                            animate={{ width: `${Math.min(pct, 100)}%` }}
                                            transition={{ duration: 0.8, delay: 0.2 }}
                                            style={{ ...styles.dimFill, background: color }}
                                        />
                                    </div>
                                    <div style={{ ...styles.dimScore, color }}>{pct.toFixed(0)}</div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}

            {/* Operations log */}
            {opLog.length > 0 && (
                <div style={styles.section}>
                    <h3 style={styles.sectionTitle}>Operations Log ({opLog.length})</h3>
                    <div style={styles.opTable}>
                        <div style={styles.opHeader}>
                            <span style={{ ...styles.opCell, flex: 2 }}>Operation</span>
                            <span style={{ ...styles.opCell, flex: 2 }}>Column</span>
                            <span style={{ ...styles.opCell, flex: 3 }}>Action</span>
                            <span style={{ ...styles.opCell, flex: 1 }}>Rows</span>
                        </div>
                        {opLog.slice(0, 50).map((op, i) => (
                            <div key={i} style={styles.opRow}>
                                <span style={{ ...styles.opCell, flex: 2, color: '#a5b4fc', fontWeight: 600 }}>
                                    {op.operation || '—'}
                                </span>
                                <span style={{ ...styles.opCell, flex: 2, color: '#ffffff' }}>
                                    {op.column || '—'}
                                </span>
                                <span style={{ ...styles.opCell, flex: 3, color: 'rgba(255,255,255,0.5)' }}>
                                    {op.action || op.method || '—'}
                                </span>
                                <span style={{ ...styles.opCell, flex: 1, color: 'rgba(255,255,255,0.35)' }}>
                                    {op.rows_affected || '—'}
                                </span>
                            </div>
                        ))}
                        {opLog.length > 50 && (
                            <div style={styles.opMore}>... and {opLog.length - 50} more operations</div>
                        )}
                    </div>
                </div>
            )}

            <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={onNext}
                style={styles.nextBtn}
            >
                📥 View Downloads →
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
    metricsGrid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
        gap: '16px', marginBottom: '36px',
    },
    metricCard: {
        padding: '28px 22px', borderRadius: '16px',
        border: '1px solid rgba(255,255,255,0.05)',
        borderTop: '3px solid',
        background: 'rgba(255,255,255,0.02)',
        textAlign: 'center',
    },
    metricValue: {
        fontSize: '36px', fontWeight: 900, letterSpacing: '-1px',
        lineHeight: 1, marginBottom: '8px',
    },
    metricLabel: {
        fontSize: '14px', fontWeight: 600, color: 'rgba(255,255,255,0.7)',
        marginBottom: '2px',
    },
    metricSub: {
        fontSize: '12px', color: 'rgba(255,255,255,0.25)',
    },
    section: { marginBottom: '36px' },
    sectionTitle: {
        fontSize: '18px', fontWeight: 700, color: '#ffffff',
        marginBottom: '16px',
    },
    dimGrid: { display: 'flex', flexDirection: 'column', gap: '10px' },
    dimRow: {
        display: 'flex', alignItems: 'center', gap: '14px',
    },
    dimLabel: {
        width: '140px', fontSize: '13px', fontWeight: 500,
        color: 'rgba(255,255,255,0.6)', textTransform: 'capitalize',
    },
    dimTrack: {
        flex: 1, height: '6px', borderRadius: '3px',
        background: 'rgba(255,255,255,0.05)', overflow: 'hidden',
    },
    dimFill: {
        height: '100%', borderRadius: '3px',
    },
    dimScore: {
        width: '36px', fontSize: '13px', fontWeight: 700, textAlign: 'right',
    },
    opTable: {
        borderRadius: '14px', border: '1px solid rgba(255,255,255,0.05)',
        overflow: 'hidden',
    },
    opHeader: {
        display: 'flex', padding: '10px 16px',
        background: 'rgba(255,255,255,0.03)',
        borderBottom: '1px solid rgba(255,255,255,0.04)',
        fontSize: '11px', fontWeight: 700,
        color: 'rgba(255,255,255,0.35)', textTransform: 'uppercase',
        letterSpacing: '0.5px',
    },
    opRow: {
        display: 'flex', padding: '10px 16px',
        borderBottom: '1px solid rgba(255,255,255,0.02)',
        fontSize: '13px',
    },
    opCell: {
        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
        paddingRight: '8px',
    },
    opMore: {
        padding: '10px 16px', fontSize: '12px',
        color: 'rgba(255,255,255,0.25)', textAlign: 'center',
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

export default ResultsStep;
