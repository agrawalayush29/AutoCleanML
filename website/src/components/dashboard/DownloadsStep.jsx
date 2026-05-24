import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';

const CATEGORY_ICONS = {
    data: '📄',
    report: '📝',
    visualization: '📊',
    pipeline: '⚙️',
    other: '📁',
};

const CATEGORY_LABELS = {
    data: 'Cleaned Data',
    report: 'Reports',
    visualization: 'Visualizations',
    pipeline: 'Pipeline',
    other: 'Other',
};

const DownloadsStep = ({ api, jobId }) => {
    const [files, setFiles] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        if (!jobId) return;
        fetch(`${api}/pipeline/files/${jobId}`)
            .then(r => r.json())
            .then(data => {
                setFiles(data.files || []);
                setLoading(false);
            })
            .catch(() => setLoading(false));
    }, [api, jobId]);

    const formatSize = (bytes) => {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
        return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
    };

    const download = (filePath) => {
        window.open(`${api}/pipeline/download/${jobId}/${filePath}`, '_blank');
    };

    // Group files by category
    const grouped = {};
    files.forEach(f => {
        const cat = f.category || 'other';
        if (!grouped[cat]) grouped[cat] = [];
        grouped[cat].push(f);
    });

    if (loading) {
        return (
            <div style={{ color: 'rgba(255,255,255,0.5)', padding: '60px', textAlign: 'center' }}>
                Loading output files...
            </div>
        );
    }

    return (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <h1 style={styles.title}>Downloads</h1>
            <p style={styles.subtitle}>
                All pipeline outputs are ready. Click any file to download.
            </p>

            {files.length === 0 ? (
                <div style={styles.empty}>No output files found. Run the pipeline first.</div>
            ) : (
                <div style={styles.groups}>
                    {Object.entries(grouped).map(([cat, catFiles]) => (
                        <div key={cat} style={styles.group}>
                            <div style={styles.groupHeader}>
                                <span style={styles.groupIcon}>{CATEGORY_ICONS[cat] || '📁'}</span>
                                <span style={styles.groupLabel}>{CATEGORY_LABELS[cat] || cat}</span>
                                <span style={styles.groupCount}>{catFiles.length} files</span>
                            </div>
                            <div style={styles.fileList}>
                                {catFiles.map((f, i) => (
                                    <motion.div
                                        key={i}
                                        whileHover={{ background: 'rgba(99,102,241,0.06)' }}
                                        onClick={() => download(f.path)}
                                        style={styles.fileRow}
                                    >
                                        <div style={styles.fileInfo}>
                                            <div style={styles.fileName}>{f.name}</div>
                                            <div style={styles.filePath}>{f.path}</div>
                                        </div>
                                        <div style={styles.fileSize}>{formatSize(f.size)}</div>
                                        <div style={styles.downloadBtn}>⬇</div>
                                    </motion.div>
                                ))}
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* Download all as summary */}
            {files.length > 0 && (
                <div style={styles.summaryCard}>
                    <div style={styles.summaryText}>
                        {files.length} files · {formatSize(files.reduce((s, f) => s + f.size, 0))} total
                    </div>
                </div>
            )}
        </motion.div>
    );
};

const styles = {
    title: {
        fontSize: '32px', fontWeight: 800, color: '#ffffff',
        marginBottom: '8px', letterSpacing: '-1px',
    },
    subtitle: {
        fontSize: '16px', color: 'rgba(255,255,255,0.45)',
        marginBottom: '32px', lineHeight: 1.6,
    },
    empty: {
        padding: '60px 40px', textAlign: 'center',
        borderRadius: '18px', border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        color: 'rgba(255,255,255,0.35)', fontSize: '15px',
    },
    groups: {
        display: 'flex', flexDirection: 'column', gap: '24px',
    },
    group: {
        borderRadius: '16px', border: '1px solid rgba(255,255,255,0.05)',
        overflow: 'hidden',
    },
    groupHeader: {
        display: 'flex', alignItems: 'center', gap: '10px',
        padding: '14px 20px',
        background: 'rgba(255,255,255,0.03)',
        borderBottom: '1px solid rgba(255,255,255,0.04)',
    },
    groupIcon: { fontSize: '18px' },
    groupLabel: {
        fontSize: '14px', fontWeight: 700, color: '#ffffff',
    },
    groupCount: {
        marginLeft: 'auto', fontSize: '12px', fontWeight: 500,
        color: 'rgba(255,255,255,0.3)',
    },
    fileList: {},
    fileRow: {
        display: 'flex', alignItems: 'center', gap: '16px',
        padding: '14px 20px',
        borderBottom: '1px solid rgba(255,255,255,0.02)',
        cursor: 'pointer', transition: 'all 0.2s',
    },
    fileInfo: { flex: 1 },
    fileName: {
        fontSize: '14px', fontWeight: 600, color: '#ffffff',
    },
    filePath: {
        fontSize: '12px', color: 'rgba(255,255,255,0.25)', marginTop: '2px',
    },
    fileSize: {
        fontSize: '13px', fontWeight: 500, color: 'rgba(255,255,255,0.4)',
        whiteSpace: 'nowrap',
    },
    downloadBtn: {
        width: '36px', height: '36px', borderRadius: '10px',
        background: 'rgba(99,102,241,0.1)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: '16px', color: '#a5b4fc', flexShrink: 0,
    },
    summaryCard: {
        marginTop: '24px', padding: '16px 20px',
        borderRadius: '12px', background: 'rgba(99,102,241,0.06)',
        border: '1px solid rgba(99,102,241,0.15)',
        textAlign: 'center',
    },
    summaryText: {
        fontSize: '14px', fontWeight: 600, color: '#a5b4fc',
    },
};

export default DownloadsStep;
