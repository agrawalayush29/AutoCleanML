import React from 'react';
import { motion } from 'framer-motion';

const modules = [
    { icon: '📊', title: 'Data Profiler', desc: 'Performs comprehensive statistical analysis — distribution shapes, null patterns, cardinality, and correlation matrices for every column.' },
    { icon: '🧠', title: 'Semantic Analyzer', desc: 'Uses LLM-powered inference to understand what each column represents — age, income, email, date — going beyond dtype detection.', tag: 'LLM Powered' },
    { icon: '⚡', title: 'Intelligent Decision Engine', desc: 'Selects the optimal preprocessing strategy per column based on data context, distribution, and semantic type analysis.' },
    { icon: '🔧', title: 'Transformation Engine', desc: 'Executes all cleaning operations — imputation, outlier handling, encoding, feature engineering — in a parallelized pipeline.' },
    { icon: '✅', title: 'Validation & Quality Checker', desc: 'Scores the cleaned dataset on completeness, consistency, accuracy, and conformity. Generates a detailed quality report.' },
    { icon: '🔄', title: 'RL Learning System', desc: 'Accepts user feedback on cleaning decisions and adjusts strategy selection weights using a lightweight reward-based learning loop.' },
];

const containerVariants = {
    hidden: {},
    visible: { transition: { staggerChildren: 0.1 } },
};

const cardVariants = {
    hidden: { opacity: 0, y: 40, scale: 0.97 },
    visible: { opacity: 1, y: 0, scale: 1, transition: { duration: 0.5, ease: 'easeOut' } },
};

const Modules = () => {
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
                    <span style={styles.label}>Architecture</span>
                    <h2 style={styles.title}>Core Architecture</h2>
                    <p style={styles.subtitle}>Six specialized modules working in concert to deliver autonomous data preparation.</p>
                </motion.div>

                <motion.div
                    variants={containerVariants}
                    initial="hidden"
                    whileInView="visible"
                    viewport={{ once: true, margin: '-60px' }}
                    style={styles.grid}
                >
                    {modules.map((mod, i) => (
                        <motion.div
                            key={i}
                            variants={cardVariants}
                            whileHover={{ y: -6, borderColor: 'rgba(99,102,241,0.25)' }}
                            style={styles.card}
                        >
                            <div style={styles.cardTop}>
                                <span style={styles.icon}>{mod.icon}</span>
                                {mod.tag && <span style={styles.tag}>{mod.tag}</span>}
                            </div>
                            <h3 style={styles.cardTitle}>{mod.title}</h3>
                            <p style={styles.cardDesc}>{mod.desc}</p>
                            <div style={styles.cardNumber}>{String(i + 1).padStart(2, '0')}</div>
                        </motion.div>
                    ))}
                </motion.div>
            </div>
        </section>
    );
};

const styles = {
    section: {
        padding: '120px 24px',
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
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: '24px',
    },
    card: {
        position: 'relative',
        padding: '36px 28px',
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(16px)',
        overflow: 'hidden',
        cursor: 'default',
        transition: 'all 0.3s ease',
    },
    cardTop: {
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        marginBottom: '20px',
    },
    icon: {
        fontSize: '28px',
    },
    tag: {
        padding: '4px 12px',
        borderRadius: '100px',
        background: 'rgba(99,102,241,0.12)',
        border: '1px solid rgba(99,102,241,0.2)',
        fontSize: '11px',
        fontWeight: 600,
        color: '#a5b4fc',
        letterSpacing: '0.5px',
    },
    cardTitle: {
        fontSize: '18px',
        fontWeight: 700,
        color: '#ffffff',
        marginBottom: '10px',
        letterSpacing: '-0.2px',
    },
    cardDesc: {
        fontSize: '14px',
        lineHeight: 1.7,
        color: 'rgba(255,255,255,0.45)',
    },
    cardNumber: {
        position: 'absolute',
        bottom: '16px',
        right: '20px',
        fontSize: '48px',
        fontWeight: 900,
        color: 'rgba(255,255,255,0.03)',
        letterSpacing: '-2px',
        lineHeight: 1,
    },
};

// Override grid on mobile via media query fallback
if (typeof window !== 'undefined' && window.innerWidth < 768) {
    styles.grid.gridTemplateColumns = '1fr';
}

export default Modules;
