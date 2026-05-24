import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';

const steps = [
    { icon: '📤', label: 'Upload CSV' },
    { icon: '📊', label: 'Profile' },
    { icon: '🧠', label: 'Analyze' },
    { icon: '⚡', label: 'Decide' },
    { icon: '🔧', label: 'Transform' },
    { icon: '✅', label: 'Validate' },
    { icon: '📥', label: 'Export' },
];

const containerVariants = {
    hidden: {},
    visible: { transition: { staggerChildren: 0.1 } },
};

const stepVariants = {
    hidden: { opacity: 0, y: 30 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.5 } },
};

const Workflow = () => {
    const [isMobile, setIsMobile] = useState(false);

    useEffect(() => {
        const check = () => setIsMobile(window.innerWidth < 768);
        check();
        window.addEventListener('resize', check);
        return () => window.removeEventListener('resize', check);
    }, []);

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
                    <span style={styles.label}>Pipeline</span>
                    <h2 style={styles.title}>How It Works</h2>
                    <p style={styles.subtitle}>Seven automated stages from raw data to production-ready datasets.</p>
                </motion.div>

                <motion.div
                    variants={containerVariants}
                    initial="hidden"
                    whileInView="visible"
                    viewport={{ once: true, margin: '-60px' }}
                    style={{
                        ...styles.flow,
                        flexDirection: isMobile ? 'column' : 'row',
                        alignItems: isMobile ? 'center' : 'stretch',
                    }}
                >
                    {steps.map((step, i) => (
                        <React.Fragment key={i}>
                            <motion.div variants={stepVariants} style={styles.stepCard}>
                                <div style={styles.stepNum}>{String(i + 1).padStart(2, '0')}</div>
                                <span style={styles.stepIcon}>{step.icon}</span>
                                <span style={styles.stepLabel}>{step.label}</span>
                            </motion.div>
                            {i < steps.length - 1 && (
                                <motion.div
                                    variants={stepVariants}
                                    style={{
                                        ...styles.connector,
                                        ...(isMobile ? styles.connectorV : styles.connectorH),
                                    }}
                                >
                                    <div style={{
                                        ...(isMobile ? styles.connectorLineV : styles.connectorLineH),
                                    }} />
                                    <div style={styles.connectorDot} />
                                </motion.div>
                            )}
                        </React.Fragment>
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
        top: '40%',
        left: '50%',
        transform: 'translate(-50%,-50%)',
        width: '1000px',
        height: '300px',
        background: 'radial-gradient(ellipse, rgba(139,92,246,0.06) 0%, transparent 70%)',
        pointerEvents: 'none',
    },
    container: {
        maxWidth: '1200px',
        margin: '0 auto',
        position: 'relative',
        zIndex: 2,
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
        maxWidth: '460px',
        margin: '0 auto',
        lineHeight: 1.6,
    },
    flow: {
        display: 'flex',
        justifyContent: 'center',
        gap: '0',
    },
    stepCard: {
        position: 'relative',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '10px',
        padding: '28px 20px',
        borderRadius: '16px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(12px)',
        minWidth: '110px',
        textAlign: 'center',
    },
    stepNum: {
        fontSize: '11px',
        fontWeight: 700,
        color: 'rgba(99,102,241,0.5)',
        letterSpacing: '1px',
    },
    stepIcon: {
        fontSize: '28px',
    },
    stepLabel: {
        fontSize: '13px',
        fontWeight: 600,
        color: 'rgba(255,255,255,0.7)',
    },
    connector: {
        position: 'relative',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
    },
    connectorH: {
        width: '32px',
        flexShrink: 0,
    },
    connectorV: {
        height: '32px',
        flexShrink: 0,
    },
    connectorLineH: {
        width: '100%',
        height: '1px',
        background: 'linear-gradient(90deg, rgba(99,102,241,0.3), rgba(139,92,246,0.3))',
    },
    connectorLineV: {
        width: '1px',
        height: '100%',
        background: 'linear-gradient(180deg, rgba(99,102,241,0.3), rgba(139,92,246,0.3))',
    },
    connectorDot: {
        position: 'absolute',
        width: '6px',
        height: '6px',
        borderRadius: '50%',
        background: '#6366f1',
        boxShadow: '0 0 8px rgba(99,102,241,0.5)',
    },
};

export default Workflow;
