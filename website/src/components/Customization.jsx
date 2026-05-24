import React from 'react';
import { motion } from 'framer-motion';

const options = [
    { icon: '🔧', title: 'Override Strategies', desc: 'Override any automated decision — choose your own imputation, encoding, or outlier method per column.' },
    { icon: '🎯', title: 'Confirm Target Column', desc: 'AutoCleanML detects the most likely target variable, but you always have the final say before training.' },
    { icon: '🔤', title: 'Encoding Selection', desc: 'Choose between one-hot, label, frequency, or binary encoding. The engine suggests, you decide.' },
    { icon: '✂️', title: 'Train/Test Split Control', desc: 'Set your own split ratio, stratification, and random state. Defaults to 80/20 with stratified sampling.' },
];

const containerVariants = {
    hidden: {},
    visible: { transition: { staggerChildren: 0.12 } },
};

const cardVariants = {
    hidden: { opacity: 0, y: 30 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.5 } },
};

const Customization = () => {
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
                    <span style={styles.label}>Control</span>
                    <h2 style={styles.title}>
                        Full Customization,
                        <br />
                        <span style={styles.gradientText}>Zero Compromise</span>
                    </h2>
                    <p style={styles.subtitle}>Automation doesn't mean losing control. Override any decision at any stage.</p>
                </motion.div>

                <motion.div
                    variants={containerVariants}
                    initial="hidden"
                    whileInView="visible"
                    viewport={{ once: true, margin: '-60px' }}
                    style={styles.grid}
                >
                    {options.map((opt, i) => (
                        <motion.div
                            key={i}
                            variants={cardVariants}
                            whileHover={{ y: -6, borderColor: 'rgba(99,102,241,0.2)' }}
                            style={styles.card}
                        >
                            <span style={styles.icon}>{opt.icon}</span>
                            <h3 style={styles.cardTitle}>{opt.title}</h3>
                            <p style={styles.cardDesc}>{opt.desc}</p>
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
        maxWidth: '1100px',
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
        lineHeight: 1.15,
        marginBottom: '16px',
    },
    gradientText: {
        background: 'linear-gradient(135deg, #6366f1, #a78bfa)',
        WebkitBackgroundClip: 'text',
        WebkitTextFillColor: 'transparent',
    },
    subtitle: {
        fontSize: '17px',
        color: 'rgba(255,255,255,0.45)',
        maxWidth: '460px',
        margin: '0 auto',
        lineHeight: 1.6,
    },
    grid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
        gap: '24px',
    },
    card: {
        padding: '36px 28px',
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        backdropFilter: 'blur(16px)',
        cursor: 'default',
        transition: 'all 0.3s ease',
    },
    icon: {
        display: 'block',
        fontSize: '32px',
        marginBottom: '20px',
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
};

export default Customization;
