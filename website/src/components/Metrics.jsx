import React, { useEffect, useState, useRef } from 'react';
import { motion, useInView } from 'framer-motion';

const metricsData = [
    { value: 150, suffix: '+', label: 'Intelligent Preprocessing Strategies', color: '#6366f1' },
    { value: 30, suffix: '+', label: 'Data Validation Rules', color: '#8b5cf6' },
    { value: 95, suffix: '%', label: 'Automation Accuracy', color: '#3b82f6' },
    { value: 100, suffix: '%', label: 'Offline Execution', color: '#a78bfa' },
];

const Counter = ({ target, suffix, color, inView }) => {
    const [count, setCount] = useState(0);

    useEffect(() => {
        if (!inView) return;
        let start = 0;
        const duration = 2000;
        const step = Math.ceil(target / (duration / 16));
        const timer = setInterval(() => {
            start += step;
            if (start >= target) {
                setCount(target);
                clearInterval(timer);
            } else {
                setCount(start);
            }
        }, 16);
        return () => clearInterval(timer);
    }, [inView, target]);

    return (
        <span style={{ ...styles.number, color }}>
            {count}{suffix}
        </span>
    );
};

const containerVariants = {
    hidden: {},
    visible: { transition: { staggerChildren: 0.12 } },
};

const itemVariants = {
    hidden: { opacity: 0, y: 30 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.6 } },
};

const Metrics = () => {
    const ref = useRef(null);
    const inView = useInView(ref, { once: true, margin: '-100px' });

    return (
        <section style={styles.section}>
            <div style={styles.bgGlow} />
            <div style={styles.container} ref={ref}>
                <motion.div
                    variants={containerVariants}
                    initial="hidden"
                    animate={inView ? 'visible' : 'hidden'}
                    style={styles.grid}
                >
                    {metricsData.map((m, i) => (
                        <motion.div key={i} variants={itemVariants} style={styles.card}>
                            <div style={{ ...styles.glowLine, background: m.color }} />
                            <Counter target={m.value} suffix={m.suffix} color={m.color} inView={inView} />
                            <span style={styles.label}>{m.label}</span>
                        </motion.div>
                    ))}
                </motion.div>
            </div>
        </section>
    );
};

const styles = {
    section: {
        padding: '100px 24px',
        position: 'relative',
        overflow: 'hidden',
    },
    bgGlow: {
        position: 'absolute',
        top: '50%',
        left: '50%',
        transform: 'translate(-50%, -50%)',
        width: '800px',
        height: '400px',
        background: 'radial-gradient(ellipse, rgba(99,102,241,0.08) 0%, transparent 70%)',
        pointerEvents: 'none',
    },
    container: {
        maxWidth: '1100px',
        margin: '0 auto',
        position: 'relative',
        zIndex: 2,
    },
    grid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
        gap: '24px',
    },
    card: {
        position: 'relative',
        textAlign: 'center',
        padding: '44px 24px 36px',
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(12px)',
        overflow: 'hidden',
    },
    glowLine: {
        position: 'absolute',
        top: 0,
        left: '20%',
        right: '20%',
        height: '2px',
        borderRadius: '2px',
        opacity: 0.6,
    },
    number: {
        display: 'block',
        fontSize: 'clamp(40px, 5vw, 56px)',
        fontWeight: 900,
        letterSpacing: '-2px',
        lineHeight: 1,
        marginBottom: '14px',
    },
    label: {
        fontSize: '14px',
        fontWeight: 500,
        color: 'rgba(255,255,255,0.45)',
        lineHeight: 1.5,
    },
};

export default Metrics;
