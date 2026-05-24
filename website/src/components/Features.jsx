import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';

const features = [
    {
        title: 'Missing Value Intelligence',
        desc: 'Goes beyond mean/median — analyzes distribution shape, correlation, and semantic type to choose optimal imputation. Supports KNN, iterative, forward-fill, constant, and mode strategies contexually.',
        icon: '💉',
        color: '#6366f1',
    },
    {
        title: 'Logical Outlier Detection',
        desc: 'Detects outliers using IQR, Z-score, and domain-rule boundaries simultaneously. Understands that age=200 is always invalid, while salary=500K may be valid in a CEO dataset.',
        icon: '📐',
        color: '#3b82f6',
    },
    {
        title: 'Business & Domain Rules',
        desc: 'Ships with 6 industry rule sets — BFSI, Healthcare, Retail, HR, Telecom, and Generic. Each with hard constraints, regex patterns, enum checks, and date-ordering rules your team can override.',
        icon: '⚖️',
        color: '#8b5cf6',
    },
    {
        title: 'Automatic Feature Engineering',
        desc: 'Extracts year, month, day-of-week from dates. Creates frequency encodings, binary flags, and aggregate features. Detects ID columns and drops them to prevent data leakage.',
        icon: '🔬',
        color: '#a78bfa',
    },
    {
        title: 'Target Column Detection',
        desc: 'Automatically identifies the most likely target variable using cardinality analysis, column name heuristics, and user confirmation. Prevents target leakage in the pipeline.',
        icon: '🎯',
        color: '#818cf8',
    },
    {
        title: 'Pipeline Export',
        desc: 'Exports the entire cleaning pipeline as a reusable Scikit-Learn Pipeline object, JSON config, and human-readable text report. Full reproducibility in production.',
        icon: '📦',
        color: '#6366f1',
    },
];

const Features = () => {
    const [isMobile, setIsMobile] = useState(false);

    useEffect(() => {
        const check = () => setIsMobile(window.innerWidth < 900);
        check();
        window.addEventListener('resize', check);
        return () => window.removeEventListener('resize', check);
    }, []);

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
                    <span style={styles.label}>Capabilities</span>
                    <h2 style={styles.title}>
                        Intelligent Features
                        <br />
                        <span style={styles.gradientText}>Built for Production</span>
                    </h2>
                </motion.div>

                <div style={styles.rows}>
                    {features.map((f, i) => {
                        const isReversed = i % 2 !== 0;
                        return (
                            <motion.div
                                key={i}
                                initial={{ opacity: 0, y: 40 }}
                                whileInView={{ opacity: 1, y: 0 }}
                                viewport={{ once: true, margin: '-60px' }}
                                transition={{ duration: 0.6, delay: 0.1 }}
                                style={{
                                    ...styles.row,
                                    flexDirection: isMobile ? 'column' : isReversed ? 'row-reverse' : 'row',
                                }}
                            >
                                {/* Text */}
                                <div style={styles.textBlock}>
                                    <div style={{ ...styles.featureIcon, background: `linear-gradient(135deg, ${f.color}, ${f.color}88)` }}>
                                        {f.icon}
                                    </div>
                                    <h3 style={styles.featureTitle}>{f.title}</h3>
                                    <p style={styles.featureDesc}>{f.desc}</p>
                                </div>

                                {/* Visual placeholder */}
                                <div style={styles.visualBlock}>
                                    <div style={styles.visualInner}>
                                        <div style={{ ...styles.visualGlow, background: `radial-gradient(circle, ${f.color}15 0%, transparent 70%)` }} />
                                        <span style={styles.visualEmoji}>{f.icon}</span>
                                        <div style={styles.visualLines}>
                                            {[...Array(4)].map((_, j) => (
                                                <div key={j} style={{
                                                    ...styles.visualLine,
                                                    width: `${50 + j * 12}%`,
                                                    opacity: 0.15 - j * 0.03,
                                                }} />
                                            ))}
                                        </div>
                                    </div>
                                </div>
                            </motion.div>
                        );
                    })}
                </div>
            </div>
        </section>
    );
};

const styles = {
    section: {
        padding: '120px 24px',
    },
    container: {
        maxWidth: '1100px',
        margin: '0 auto',
    },
    header: {
        textAlign: 'center',
        marginBottom: '80px',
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
        lineHeight: 1.15,
    },
    gradientText: {
        background: 'linear-gradient(135deg, #6366f1, #a78bfa)',
        WebkitBackgroundClip: 'text',
        WebkitTextFillColor: 'transparent',
    },
    rows: {
        display: 'flex',
        flexDirection: 'column',
        gap: '72px',
    },
    row: {
        display: 'flex',
        gap: '48px',
        alignItems: 'center',
    },
    textBlock: {
        flex: 1,
    },
    featureIcon: {
        width: '52px',
        height: '52px',
        borderRadius: '14px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontSize: '24px',
        marginBottom: '20px',
        boxShadow: '0 4px 20px rgba(99,102,241,0.15)',
    },
    featureTitle: {
        fontSize: '24px',
        fontWeight: 700,
        color: '#ffffff',
        marginBottom: '12px',
        letterSpacing: '-0.5px',
    },
    featureDesc: {
        fontSize: '16px',
        lineHeight: 1.75,
        color: 'rgba(255,255,255,0.5)',
        maxWidth: '480px',
    },
    visualBlock: {
        flex: 1,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
    },
    visualInner: {
        position: 'relative',
        width: '100%',
        maxWidth: '400px',
        aspectRatio: '4/3',
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(12px)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        overflow: 'hidden',
        padding: '32px',
    },
    visualGlow: {
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
    },
    visualEmoji: {
        fontSize: '48px',
        marginBottom: '24px',
        filter: 'drop-shadow(0 4px 12px rgba(0,0,0,0.3))',
    },
    visualLines: {
        display: 'flex',
        flexDirection: 'column',
        gap: '8px',
        width: '100%',
    },
    visualLine: {
        height: '6px',
        borderRadius: '3px',
        background: 'rgba(255,255,255,0.08)',
    },
};

export default Features;
