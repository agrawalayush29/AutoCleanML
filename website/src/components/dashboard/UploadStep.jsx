import React, { useState, useRef } from 'react';
import { motion } from 'framer-motion';

const UploadStep = ({ api, onUploadComplete }) => {
    const [dragging, setDragging] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState(null);
    const [localPath, setLocalPath] = useState('');
    const [mode, setMode] = useState('browser'); // browser | local
    const fileRef = useRef(null);

    const handleFile = async (file) => {
        if (!file) return;
        setUploading(true);
        setError(null);
        try {
            const form = new FormData();
            form.append('file', file);
            const res = await fetch(`${api}/pipeline/upload`, { method: 'POST', body: form });
            if (!res.ok) throw new Error(await res.text());
            const data = await res.json();
            onUploadComplete(data);
        } catch (e) {
            setError(e.message);
        } finally {
            setUploading(false);
        }
    };

    const handleLocalPath = async () => {
        if (!localPath.trim()) return;
        setUploading(true);
        setError(null);
        try {
            const form = new FormData();
            form.append('file_path', localPath.trim());
            const res = await fetch(`${api}/pipeline/upload-path`, { method: 'POST', body: form });
            if (!res.ok) throw new Error(await res.text());
            const data = await res.json();
            onUploadComplete(data);
        } catch (e) {
            setError(e.message);
        } finally {
            setUploading(false);
        }
    };

    const onDrop = (e) => {
        e.preventDefault();
        setDragging(false);
        const file = e.dataTransfer.files[0];
        if (file) handleFile(file);
    };

    return (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <h1 style={styles.title}>Upload Dataset</h1>
            <p style={styles.subtitle}>Upload a CSV or Parquet file to begin the cleaning pipeline.</p>

            {/* Mode Toggle */}
            <div style={styles.modeRow}>
                {['browser', 'local'].map((m) => (
                    <div
                        key={m}
                        onClick={() => setMode(m)}
                        style={{
                            ...styles.modeBtn,
                            ...(mode === m ? styles.modeBtnActive : {}),
                        }}
                    >
                        {m === 'browser' ? '📤 Browser Upload' : '🗂️ Local File Path'}
                    </div>
                ))}
            </div>

            {mode === 'browser' ? (
                <div
                    style={{ ...styles.dropZone, ...(dragging ? styles.dropZoneActive : {}) }}
                    onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={onDrop}
                    onClick={() => fileRef.current?.click()}
                >
                    <input
                        ref={fileRef}
                        type="file"
                        accept=".csv,.parquet"
                        style={{ display: 'none' }}
                        onChange={(e) => handleFile(e.target.files[0])}
                    />
                    {uploading ? (
                        <div style={styles.uploading}>
                            <div style={styles.spinner} />
                            <span>Uploading & analyzing...</span>
                        </div>
                    ) : (
                        <>
                            <div style={styles.dropIcon}>📂</div>
                            <div style={styles.dropTitle}>Drop your CSV or Parquet here</div>
                            <div style={styles.dropHint}>or click to browse · any size · UTF-8 / latin-1</div>
                        </>
                    )}
                </div>
            ) : (
                <div style={styles.localBlock}>
                    <p style={styles.localHint}>
                        Enter the full path to your file on disk. Ideal for large datasets (15 GB+) — reads directly from disk.
                    </p>
                    <div style={styles.localRow}>
                        <input
                            type="text"
                            value={localPath}
                            onChange={(e) => setLocalPath(e.target.value)}
                            placeholder="C:\data\my_dataset.csv"
                            style={styles.localInput}
                        />
                        <button
                            onClick={handleLocalPath}
                            disabled={uploading || !localPath.trim()}
                            style={{
                                ...styles.localBtn,
                                opacity: uploading || !localPath.trim() ? 0.5 : 1,
                            }}
                        >
                            {uploading ? '⏳' : '📂'} Load
                        </button>
                    </div>
                </div>
            )}

            {error && (
                <div style={styles.error}>❌ {error}</div>
            )}
        </motion.div>
    );
};

const styles = {
    title: {
        fontSize: '32px',
        fontWeight: 800,
        color: '#ffffff',
        marginBottom: '8px',
        letterSpacing: '-1px',
    },
    subtitle: {
        fontSize: '16px',
        color: 'rgba(255,255,255,0.45)',
        marginBottom: '32px',
        lineHeight: 1.6,
    },
    modeRow: {
        display: 'flex',
        gap: '12px',
        marginBottom: '24px',
    },
    modeBtn: {
        padding: '10px 20px',
        borderRadius: '10px',
        border: '1px solid rgba(255,255,255,0.08)',
        background: 'rgba(255,255,255,0.02)',
        color: 'rgba(255,255,255,0.5)',
        fontSize: '14px',
        fontWeight: 600,
        cursor: 'pointer',
        transition: 'all 0.2s',
        fontFamily: 'Inter, sans-serif',
    },
    modeBtnActive: {
        background: 'rgba(99,102,241,0.12)',
        borderColor: 'rgba(99,102,241,0.3)',
        color: '#a5b4fc',
    },
    dropZone: {
        border: '2px dashed rgba(255,255,255,0.1)',
        borderRadius: '18px',
        padding: '64px 40px',
        textAlign: 'center',
        cursor: 'pointer',
        transition: 'all 0.3s',
        background: 'rgba(255,255,255,0.01)',
    },
    dropZoneActive: {
        borderColor: '#6366f1',
        background: 'rgba(99,102,241,0.05)',
    },
    dropIcon: { fontSize: '48px', marginBottom: '16px' },
    dropTitle: {
        fontSize: '18px',
        fontWeight: 700,
        color: '#ffffff',
        marginBottom: '8px',
    },
    dropHint: {
        fontSize: '14px',
        color: 'rgba(255,255,255,0.35)',
    },
    uploading: {
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '16px',
        color: '#a5b4fc',
        fontSize: '15px',
        fontWeight: 600,
    },
    spinner: {
        width: '32px',
        height: '32px',
        border: '3px solid rgba(99,102,241,0.2)',
        borderTop: '3px solid #6366f1',
        borderRadius: '50%',
        animation: 'spin 1s linear infinite',
    },
    localBlock: {
        padding: '32px',
        borderRadius: '18px',
        border: '1px solid rgba(255,255,255,0.06)',
        background: 'rgba(255,255,255,0.02)',
    },
    localHint: {
        fontSize: '14px',
        color: 'rgba(255,255,255,0.4)',
        marginBottom: '20px',
        lineHeight: 1.6,
    },
    localRow: {
        display: 'flex',
        gap: '12px',
    },
    localInput: {
        flex: 1,
        padding: '14px 18px',
        borderRadius: '12px',
        border: '1px solid rgba(255,255,255,0.08)',
        background: 'rgba(255,255,255,0.03)',
        color: '#ffffff',
        fontSize: '14px',
        fontFamily: 'Inter, monospace',
        outline: 'none',
    },
    localBtn: {
        padding: '14px 24px',
        borderRadius: '12px',
        border: 'none',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        color: '#fff',
        fontSize: '14px',
        fontWeight: 700,
        cursor: 'pointer',
        fontFamily: 'Inter, sans-serif',
        whiteSpace: 'nowrap',
    },
    error: {
        marginTop: '20px',
        padding: '14px 20px',
        borderRadius: '12px',
        background: 'rgba(255,64,96,0.08)',
        border: '1px solid rgba(255,64,96,0.2)',
        color: '#ff6b6b',
        fontSize: '14px',
        fontWeight: 500,
    },
};

// Inject spinner keyframe
if (typeof document !== 'undefined') {
    const styleEl = document.createElement('style');
    styleEl.textContent = `@keyframes spin { to { transform: rotate(360deg); } }`;
    document.head.appendChild(styleEl);
}

export default UploadStep;
