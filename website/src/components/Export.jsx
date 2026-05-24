import React from 'react';
import { motion } from 'framer-motion';

const exports = [
    { icon: '📄', title: 'Cleaned CSV', desc: 'Production-ready CSV with all transformations applied.' },
    { icon: '🧊', title: 'Parquet', desc: 'Columnar format, 10–30× faster reads for large datasets.' },
    { icon: '📝', title: 'Text Report', desc: 'Human-readable summary of all cleaning decisions and statistics.' },
    { icon: '📊', title: 'Visualizations', desc: 'Auto-generated charts — distributions, correlations, missing patterns.' },
    { icon: '⚙️', title: 'Scikit-Learn Pipeline', desc: 'Reusable pipeline object. Apply the same transformations to new data.' },
];

const containerVariants = {
    hidden: {},
    visible: { transition: { staggerChildren: 0.1 } },
};

const itemVariants = {
    hidden: { opacity: 0, y: 25 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.5 } },
};

const Export = () => {
    return (
        <section style={styles.section}>
            <div style={styles.bgGlow} />
            <div style={styles.container}>
                <motion.div
                    initial={{ opacity: 0, y: 30 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, margin: '-80px' }}
                    transition={{ duration: 0.7 }}
                    style={styles.header}
                >
                    <span style={styles.label}>Output</span>
                    <h2 style={styles.title}>Export Everything</h2>
                    <p style={styles.subtitle}>Multiple output formats for every stage of your ML workflow.</p>
                </motion.div>

                <motion.div
                    variants={containerVariants}
                    initial="hidden"
                    whileInView="visible"
                    viewport={{ once: true, margin: '-60px' }}
                    style={styles.grid}
                >
                    {exports.map((exp, i) => (
                        <motion.div
                            key={i}
                            variants={itemVariants}
                            whileHover={{ y: -6, boxShadow: '0 12px 40px rgba(99,102,241,0.1)' }}
                            style={styles.card}
                        >
                            <span style={styles.icon}>{exp.icon}</span>
                            <div>
                                <h3 style={styles.cardTitle}>{exp.title}</h3>
                                <p style={styles.cardDesc}>{exp.desc}</p>
                            </div>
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
        position: 'relative',
        overflow: 'hidden',
    },
    bgGlow: {
        position: 'absolute',
        bottom: '0',
        left: '50%',
        transform: 'translateX(-50%)',
        width: '800px',
        height: '400px',
        background: 'radial-gradient(ellipse, rgba(99,102,241,0.06) 0%, transparent 70%)',
        pointerEvents: 'none',
    },
    container: {
        maxWidth: '900px',
        margin: '0 auto',
        position: 'relative',
        zIndex: 2,
    },
    header: {
        textAlign: 'center',
        marginBottom: '56px',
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
        maxWidth: '400px',
        margin: '0 auto',
        lineHeight: 1.6,
    },
    grid: {
        display: 'flex',
        flexDirection: 'column',
        gap: '16px',
    },
    card: {
        display: 'flex',
        alignItems: 'center',
        gap: '20px',
        padding: '24px 28px',
        borderRadius: '16px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(12px)',
        cursor: 'default',
        transition: 'all 0.3s ease',
    },
    icon: {
        fontSize: '28px',
        flexShrink: 0,
    },
    cardTitle: {
        fontSize: '16px',
        fontWeight: 700,
        color: '#ffffff',
        marginBottom: '4px',
    },
    cardDesc: {
        fontSize: '14px',
        color: 'rgba(255,255,255,0.45)',
        lineHeight: 1.5,
    },
};

export default Export;
