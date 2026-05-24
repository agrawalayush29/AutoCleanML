import React from 'react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';

const Hero = () => {
    const navigate = useNavigate();
    return (
        <section style={styles.section}>
            {/* Animated background elements */}
            <div style={styles.bgGlow} />
            <div style={styles.bgGlow2} />
            <div style={styles.gridOverlay} />

            {/* Floating orbs */}
            {[...Array(5)].map((_, i) => (
                <motion.div
                    key={i}
                    style={{
                        ...styles.orb,
                        width: 120 + i * 60,
                        height: 120 + i * 60,
                        left: `${10 + i * 18}%`,
                        top: `${15 + (i % 3) * 20}%`,
                        background: `radial-gradient(circle, ${i % 2 === 0 ? 'rgba(99,102,241,0.08)' : 'rgba(139,92,246,0.06)'} 0%, transparent 70%)`,
                    }}
                    animate={{
                        y: [0, -20, 0],
                        scale: [1, 1.05, 1],
                    }}
                    transition={{
                        duration: 6 + i,
                        repeat: Infinity,
                        ease: 'easeInOut',
                        delay: i * 0.5,
                    }}
                />
            ))}

            <div style={styles.content}>
                {/* Badge */}
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.6 }}
                    style={styles.badge}
                >
                    <span style={styles.badgeDot} />
                    Autonomous AI Engine
                </motion.div>

                {/* Headline */}
                <motion.h1
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.8, delay: 0.2 }}
                    style={styles.headline}
                >
                    Autonomous Data
                    <br />
                    Preparation
                    <br />
                    <span style={styles.gradientText}>Powered by AI</span>
                </motion.h1>

                {/* Subtext */}
                <motion.p
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.8, delay: 0.4 }}
                    style={styles.subtext}
                >
                    Transform raw CSV files into clean, model-ready datasets using semantic
                    intelligence, domain rules, and reinforcement learning.
                </motion.p>

                {/* Buttons */}
                <motion.div
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.8, delay: 0.6 }}
                    style={styles.btnRow}
                >
                    <motion.button
                        whileHover={{ scale: 1.05, boxShadow: '0 0 40px rgba(99,102,241,0.4)' }}
                        whileTap={{ scale: 0.97 }}
                        style={styles.btnPrimary}
                        onClick={() => navigate('/app')}
                    >
                        Get Started
                        <span style={styles.btnArrow}>→</span>
                    </motion.button>
                    <motion.button
                        whileHover={{ scale: 1.05, backgroundColor: 'rgba(255,255,255,0.08)' }}
                        whileTap={{ scale: 0.97 }}
                        style={styles.btnSecondary}
                    >
                        View Demo
                    </motion.button>
                </motion.div>

                {/* Trust bar */}
                <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ duration: 1, delay: 1 }}
                    style={styles.trustBar}
                >
                    <span style={styles.trustItem}>🔒 100% Offline</span>
                    <span style={styles.trustDivider} />
                    <span style={styles.trustItem}>⚡ GPU Accelerated</span>
                    <span style={styles.trustDivider} />
                    <span style={styles.trustItem}>🧠 LLM Powered</span>
                </motion.div>
            </div>
        </section>
    );
};

const styles = {
    section: {
        position: 'relative',
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '120px 24px 100px',
        overflow: 'hidden',
    },
    bgGlow: {
        position: 'absolute',
        top: '-30%',
        left: '50%',
        transform: 'translateX(-50%)',
        width: '900px',
        height: '900px',
        background: 'radial-gradient(circle, rgba(99,102,241,0.12) 0%, rgba(139,92,246,0.06) 40%, transparent 70%)',
        pointerEvents: 'none',
    },
    bgGlow2: {
        position: 'absolute',
        bottom: '-20%',
        right: '-10%',
        width: '600px',
        height: '600px',
        background: 'radial-gradient(circle, rgba(59,130,246,0.08) 0%, transparent 70%)',
        pointerEvents: 'none',
    },
    gridOverlay: {
        position: 'absolute',
        inset: 0,
        backgroundImage: `
      linear-gradient(rgba(255,255,255,0.015) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.015) 1px, transparent 1px)
    `,
        backgroundSize: '80px 80px',
        pointerEvents: 'none',
    },
    orb: {
        position: 'absolute',
        borderRadius: '50%',
        pointerEvents: 'none',
        filter: 'blur(1px)',
    },
    content: {
        position: 'relative',
        zIndex: 2,
        maxWidth: '900px',
        textAlign: 'center',
    },
    badge: {
        display: 'inline-flex',
        alignItems: 'center',
        gap: '8px',
        padding: '8px 20px',
        borderRadius: '100px',
        border: '1px solid rgba(99,102,241,0.3)',
        background: 'rgba(99,102,241,0.08)',
        fontSize: '13px',
        fontWeight: 600,
        color: '#a5b4fc',
        letterSpacing: '0.5px',
        marginBottom: '32px',
    },
    badgeDot: {
        width: '6px',
        height: '6px',
        borderRadius: '50%',
        background: '#6366f1',
        boxShadow: '0 0 8px rgba(99,102,241,0.6)',
    },
    headline: {
        fontSize: 'clamp(40px, 6vw, 72px)',
        fontWeight: 900,
        lineHeight: 1.05,
        letterSpacing: '-2px',
        color: '#ffffff',
        marginBottom: '28px',
    },
    gradientText: {
        background: 'linear-gradient(135deg, #6366f1, #a78bfa, #818cf8)',
        WebkitBackgroundClip: 'text',
        WebkitTextFillColor: 'transparent',
        backgroundClip: 'text',
    },
    subtext: {
        fontSize: 'clamp(16px, 2vw, 20px)',
        lineHeight: 1.7,
        color: 'rgba(255,255,255,0.55)',
        maxWidth: '640px',
        margin: '0 auto 44px',
        fontWeight: 400,
    },
    btnRow: {
        display: 'flex',
        gap: '16px',
        justifyContent: 'center',
        flexWrap: 'wrap',
    },
    btnPrimary: {
        display: 'inline-flex',
        alignItems: 'center',
        gap: '10px',
        padding: '16px 36px',
        borderRadius: '14px',
        border: 'none',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        color: '#fff',
        fontSize: '16px',
        fontWeight: 700,
        cursor: 'pointer',
        fontFamily: 'Inter, sans-serif',
        letterSpacing: '0.3px',
        boxShadow: '0 4px 24px rgba(99,102,241,0.3)',
    },
    btnArrow: {
        fontSize: '18px',
        fontWeight: 400,
    },
    btnSecondary: {
        display: 'inline-flex',
        alignItems: 'center',
        padding: '16px 36px',
        borderRadius: '14px',
        border: '1px solid rgba(255,255,255,0.12)',
        background: 'rgba(255,255,255,0.04)',
        color: 'rgba(255,255,255,0.8)',
        fontSize: '16px',
        fontWeight: 600,
        cursor: 'pointer',
        fontFamily: 'Inter, sans-serif',
        backdropFilter: 'blur(8px)',
    },
    trustBar: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: '20px',
        marginTop: '60px',
        flexWrap: 'wrap',
    },
    trustItem: {
        fontSize: '13px',
        fontWeight: 500,
        color: 'rgba(255,255,255,0.4)',
        letterSpacing: '0.3px',
    },
    trustDivider: {
        width: '4px',
        height: '4px',
        borderRadius: '50%',
        background: 'rgba(255,255,255,0.15)',
    },
};

export default Hero;
