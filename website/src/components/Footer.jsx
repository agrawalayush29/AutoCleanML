import React from 'react';
import { motion } from 'framer-motion';

const links = [
    { label: 'Documentation', href: '#' },
    { label: 'GitHub', href: '#' },
    { label: 'Changelog', href: '#' },
    { label: 'License', href: '#' },
];

const Footer = () => {
    return (
        <footer style={styles.footer}>
            <div style={styles.divider} />
            <div style={styles.container}>
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    transition={{ duration: 0.6 }}
                    style={styles.content}
                >
                    {/* Logo */}
                    <div style={styles.logoBlock}>
                        <div style={styles.logoMark}>
                            <span style={styles.logoIcon}>⚡</span>
                        </div>
                        <div>
                            <div style={styles.logoText}>AutoCleanML</div>
                            <div style={styles.logoSub}>Autonomous Data Preparation Engine</div>
                        </div>
                    </div>

                    {/* Links */}
                    <div style={styles.linksRow}>
                        {links.map((link, i) => (
                            <a key={i} href={link.href} style={styles.link}>
                                {link.label}
                            </a>
                        ))}
                    </div>

                    {/* Bottom */}
                    <div style={styles.bottom}>
                        <span style={styles.copyright}>
                            © {new Date().getFullYear()} AutoCleanML. Built with intelligence.
                        </span>
                        <div style={styles.socialRow}>
                            <a href="#" style={styles.socialLink}>GitHub</a>
                            <span style={styles.socialDot} />
                            <a href="#" style={styles.socialLink}>Twitter</a>
                            <span style={styles.socialDot} />
                            <a href="#" style={styles.socialLink}>LinkedIn</a>
                        </div>
                    </div>
                </motion.div>
            </div>
        </footer>
    );
};

const styles = {
    footer: {
        padding: '0 24px 48px',
        position: 'relative',
    },
    divider: {
        maxWidth: '1200px',
        margin: '0 auto 48px',
        height: '1px',
        background: 'linear-gradient(90deg, transparent, rgba(99,102,241,0.2), transparent)',
    },
    container: {
        maxWidth: '1200px',
        margin: '0 auto',
    },
    content: {
        display: 'flex',
        flexDirection: 'column',
        gap: '40px',
    },
    logoBlock: {
        display: 'flex',
        alignItems: 'center',
        gap: '14px',
    },
    logoMark: {
        width: '40px',
        height: '40px',
        borderRadius: '12px',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        boxShadow: '0 4px 16px rgba(99,102,241,0.25)',
    },
    logoIcon: {
        fontSize: '18px',
    },
    logoText: {
        fontSize: '18px',
        fontWeight: 800,
        color: '#ffffff',
        letterSpacing: '-0.5px',
    },
    logoSub: {
        fontSize: '12px',
        color: 'rgba(255,255,255,0.35)',
        fontWeight: 500,
    },
    linksRow: {
        display: 'flex',
        gap: '28px',
        flexWrap: 'wrap',
    },
    link: {
        fontSize: '14px',
        fontWeight: 500,
        color: 'rgba(255,255,255,0.4)',
        textDecoration: 'none',
        transition: 'color 0.2s',
        cursor: 'pointer',
    },
    bottom: {
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '16px',
    },
    copyright: {
        fontSize: '13px',
        color: 'rgba(255,255,255,0.25)',
        fontWeight: 400,
    },
    socialRow: {
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
    },
    socialLink: {
        fontSize: '13px',
        fontWeight: 500,
        color: 'rgba(255,255,255,0.35)',
        textDecoration: 'none',
        cursor: 'pointer',
    },
    socialDot: {
        width: '3px',
        height: '3px',
        borderRadius: '50%',
        background: 'rgba(255,255,255,0.15)',
    },
};

export default Footer;
