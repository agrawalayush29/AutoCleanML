import React from 'react';
import { motion } from 'framer-motion';

const rawRows = [
    ['John', '28', '75000', '2021-03-15', ''],
    ['Jane', '', '82000', '2020/07/22', 'NY'],
    ['Bob', '150', '-5000', 'invalid', 'CA'],
    ['Alice', '35', '91000', '2022-01-10', 'TX'],
    ['', '29', '', '2019-11-30', ''],
];

const cleanRows = [
    ['John', '28', '75000', '2021-03-15', 'Unknown'],
    ['Jane', '31', '82000', '2020-07-22', 'NY'],
    ['Bob', '45', '68000', '2022-06-01', 'CA'],
    ['Alice', '35', '91000', '2022-01-10', 'TX'],
    ['Unknown', '29', '76000', '2019-11-30', 'Unknown'],
];

const headers = ['Name', 'Age', 'Salary', 'Join Date', 'State'];

const TableBlock = ({ title, color, rows, badge, issues }) => (
    <div style={styles.tableWrapper}>
        <div style={styles.tableHeader}>
            <div style={{ ...styles.tableDot, background: color }} />
            <span style={styles.tableTitle}>{title}</span>
            {badge && <span style={{ ...styles.tableBadge, borderColor: color, color }}>{badge}</span>}
        </div>
        <div style={styles.table}>
            <div style={styles.headerRow}>
                {headers.map((h, i) => (
                    <div key={i} style={styles.th}>{h}</div>
                ))}
            </div>
            {rows.map((row, ri) => (
                <div key={ri} style={styles.tr}>
                    {row.map((cell, ci) => {
                        const isIssue = issues && issues.some(([r, c]) => r === ri && c === ci);
                        return (
                            <div key={ci} style={{
                                ...styles.td,
                                ...(isIssue ? styles.tdError : {}),
                                ...(cell === '' ? styles.tdEmpty : {}),
                            }}>
                                {cell || '—'}
                            </div>
                        );
                    })}
                </div>
            ))}
        </div>
    </div>
);

const Comparison = () => {
    const issues = [[1, 1], [2, 1], [2, 2], [2, 3], [0, 4], [1, 4], [4, 0], [4, 2], [4, 4]];

    return (
        <section style={styles.section}>
            <div style={styles.container}>
                <motion.div
                    initial={{ opacity: 0, y: 30 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, margin: '-80px' }}
                    transition={{ duration: 0.7 }}
                    style={styles.header}
                >
                    <span style={styles.label}>Transformation</span>
                    <h2 style={styles.title}>Before vs After</h2>
                    <p style={styles.subtitle}>See how AutoCleanML transforms messy, incomplete data into model-ready datasets.</p>
                </motion.div>

                <div style={styles.grid}>
                    <motion.div
                        initial={{ opacity: 0, x: -40 }}
                        whileInView={{ opacity: 1, x: 0 }}
                        viewport={{ once: true, margin: '-60px' }}
                        transition={{ duration: 0.6 }}
                    >
                        <TableBlock
                            title="Raw Dataset"
                            color="#ff4060"
                            rows={rawRows}
                            badge="9 Issues"
                            issues={issues}
                        />
                    </motion.div>

                    <motion.div
                        initial={{ opacity: 0, scale: 0.8 }}
                        whileInView={{ opacity: 1, scale: 1 }}
                        viewport={{ once: true }}
                        transition={{ duration: 0.5, delay: 0.3 }}
                        style={styles.arrow}
                    >
                        <div style={styles.arrowIcon}>→</div>
                        <span style={styles.arrowLabel}>AutoCleanML</span>
                    </motion.div>

                    <motion.div
                        initial={{ opacity: 0, x: 40 }}
                        whileInView={{ opacity: 1, x: 0 }}
                        viewport={{ once: true, margin: '-60px' }}
                        transition={{ duration: 0.6, delay: 0.2 }}
                    >
                        <TableBlock
                            title="Cleaned Dataset"
                            color="#00ff88"
                            rows={cleanRows}
                            badge="0 Issues"
                            issues={[]}
                        />
                    </motion.div>
                </div>
            </div>
        </section>
    );
};

const styles = {
    section: {
        padding: '120px 24px',
        position: 'relative',
    },
    container: {
        maxWidth: '1200px',
        margin: '0 auto',
    },
    header: {
        textAlign: 'center',
        marginBottom: '64px',
    },
    label: {
        display: 'inline-block',
        fontSize: '13px',
        fontWeight: 700,
        color: '#818cf8',
        letterSpacing: '2px',
        textTransform: 'uppercase',
        marginBottom: '16px',
    },
    title: {
        fontSize: 'clamp(32px, 4vw, 42px)',
        fontWeight: 800,
        color: '#ffffff',
        letterSpacing: '-1px',
        marginBottom: '16px',
    },
    subtitle: {
        fontSize: '17px',
        color: 'rgba(255,255,255,0.45)',
        maxWidth: '500px',
        margin: '0 auto',
        lineHeight: 1.6,
    },
    grid: {
        display: 'flex',
        alignItems: 'center',
        gap: '24px',
        flexWrap: 'wrap',
        justifyContent: 'center',
    },
    tableWrapper: {
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(12px)',
        overflow: 'hidden',
        minWidth: '420px',
        maxWidth: '480px',
        flex: 1,
    },
    tableHeader: {
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        padding: '16px 20px',
        borderBottom: '1px solid rgba(255,255,255,0.05)',
    },
    tableDot: {
        width: '8px',
        height: '8px',
        borderRadius: '50%',
    },
    tableTitle: {
        fontSize: '14px',
        fontWeight: 700,
        color: '#ffffff',
    },
    tableBadge: {
        marginLeft: 'auto',
        padding: '3px 10px',
        borderRadius: '100px',
        border: '1px solid',
        fontSize: '11px',
        fontWeight: 600,
    },
    table: {
        padding: '4px 0',
    },
    headerRow: {
        display: 'grid',
        gridTemplateColumns: 'repeat(5, 1fr)',
        padding: '10px 20px',
    },
    th: {
        fontSize: '11px',
        fontWeight: 700,
        color: 'rgba(255,255,255,0.35)',
        letterSpacing: '1px',
        textTransform: 'uppercase',
    },
    tr: {
        display: 'grid',
        gridTemplateColumns: 'repeat(5, 1fr)',
        padding: '8px 20px',
        borderTop: '1px solid rgba(255,255,255,0.03)',
    },
    td: {
        fontSize: '13px',
        fontWeight: 500,
        color: 'rgba(255,255,255,0.6)',
        fontFamily: "'Inter', monospace",
    },
    tdError: {
        color: '#ff6b6b',
        fontWeight: 600,
    },
    tdEmpty: {
        color: 'rgba(255,255,255,0.15)',
        fontStyle: 'italic',
    },
    arrow: {
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '8px',
        padding: '16px',
        flexShrink: 0,
    },
    arrowIcon: {
        width: '48px',
        height: '48px',
        borderRadius: '50%',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontSize: '20px',
        color: '#fff',
        fontWeight: 700,
        boxShadow: '0 4px 24px rgba(99,102,241,0.3)',
    },
    arrowLabel: {
        fontSize: '11px',
        fontWeight: 700,
        color: '#818cf8',
        letterSpacing: '0.5px',
    },
};

export default Comparison;
