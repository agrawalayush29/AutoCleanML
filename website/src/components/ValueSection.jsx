import React from 'react';
import { motion } from 'framer-motion';

const cards = [
    {
        icon: '🧠',
        title: 'Semantic Column Understanding',
        description: 'Automatically infers the meaning of every column — age, salary, email, date — using LLM-powered semantic analysis instead of rigid column name matching.',
        gradient: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
    },
    {
        icon: '⚡',
        title: 'Intelligent Decision Engine',
        description: 'Makes human-like preprocessing choices per column. Picks imputation strategies, outlier methods, and encoding types based on data context and distribution analysis.',
        gradient: 'linear-gradient(135deg, #3b82f6, #6366f1)',
    },
    {
        icon: '🔄',
        title: 'Reinforcement Learning Feedback',
        description: 'Learns from your corrections over time. Accepts user feedback on cleaning decisions and adjusts future behavior using a lightweight RL reward system.',
        gradient: 'linear-gradient(135deg, #8b5cf6, #a78bfa)',
    },
];

const containerVariants = {
    hidden: {},
    visible: { transition: { staggerChildren: 0.15 } },
};

const cardVariants = {
    hidden: { opacity: 0, y: 40 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.6, ease: 'easeOut' } },
};

const ValueSection = () => {
    return (
        <section style={styles.section}>
            <div style={styles.container}>
                <motion.div
                    initial={{ opacity: 0, y: 30 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.7 }}
                    viewport={{ once: true, margin: '-100px' }}
                    style={styles.header}
                >
                    <span style={styles.label}>Why AutoCleanML</span>
                    <h2 style={styles.title}>
                        Smarter Than Traditional
                        <br />
                        <span style={styles.gradientText}>Data Cleaning Tools</span>
                    </h2>
                </motion.div>

                <motion.div
                    variants={containerVariants}
                    initial="hidden"
                    whileInView="visible"
                    viewport={{ once: true, margin: '-80px' }}
                    style={styles.grid}
                >
                    {cards.map((card, i) => (
                        <motion.div
                            key={i}
                            variants={cardVariants}
                            whileHover={{
                                y: -8,
                                boxShadow: '0 20px 60px rgba(99,102,241,0.15)',
                            }}
                            style={styles.card}
                        >
                            <div style={{ ...styles.iconWrap, background: card.gradient }}>
                                <span style={styles.icon}>{card.icon}</span>
                            </div>
                            <h3 style={styles.cardTitle}>{card.title}</h3>
                            <p style={styles.cardDesc}>{card.description}</p>
                            <div style={{ ...styles.cardGlow, background: card.gradient }} />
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
        lineHeight: 1.15,
        color: '#ffffff',
        letterSpacing: '-1px',
    },
    gradientText: {
        background: 'linear-gradient(135deg, #6366f1, #a78bfa)',
        WebkitBackgroundClip: 'text',
        WebkitTextFillColor: 'transparent',
    },
    grid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
        gap: '28px',
    },
    card: {
        position: 'relative',
        padding: '40px 32px',
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.06)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(20px)',
        overflow: 'hidden',
        cursor: 'default',
        transition: 'all 0.3s ease',
    },
    iconWrap: {
        width: '56px',
        height: '56px',
        borderRadius: '14px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        marginBottom: '24px',
        boxShadow: '0 4px 20px rgba(99,102,241,0.2)',
    },
    icon: {
        fontSize: '24px',
    },
    cardTitle: {
        fontSize: '20px',
        fontWeight: 700,
        color: '#ffffff',
        marginBottom: '12px',
        letterSpacing: '-0.3px',
    },
    cardDesc: {
        fontSize: '15px',
        lineHeight: 1.7,
        color: 'rgba(255,255,255,0.5)',
        fontWeight: 400,
    },
    cardGlow: {
        position: 'absolute',
        top: 0,
        left: 0,
        right: 0,
        height: '2px',
        opacity: 0.6,
    },
};

export default ValueSection;
