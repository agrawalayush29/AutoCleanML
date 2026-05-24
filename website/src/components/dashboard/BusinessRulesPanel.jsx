import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

// ── Rule type metadata ──────────────────────────────────────────────────────
const RULE_TYPES = [
    { value: 'range', label: 'Range', icon: '📏', desc: 'Min / Max bounds' },
    { value: 'positive', label: 'Positive', icon: '➕', desc: 'Must be > 0' },
    { value: 'not_null', label: 'Not Null', icon: '🚫', desc: 'Cannot be empty' },
    { value: 'enum', label: 'Enum', icon: '📋', desc: 'Allowed value list' },
    { value: 'regex', label: 'Regex', icon: '🔤', desc: 'Pattern match' },
    { value: 'date_order', label: 'Date Order', icon: '📅', desc: 'Before / after' },
];

const SEVERITIES = [
    { value: 'error', label: 'Error', color: '#ef4444' },
    { value: 'warning', label: 'Warning', color: '#f59e0b' },
];

const FIX_ACTIONS = [
    { value: '', label: 'None' },
    { value: 'clip', label: 'Clip' },
    { value: 'set_null', label: 'Set Null' },
];

const emptyRule = () => ({
    column: '',
    type: 'range',
    min: '',
    max: '',
    values: '',
    pattern: '',
    before: '',
    severity: 'warning',
    fix: '',
    description: '',
});

// ─────────────────────────────────────────────────────────────────────────────
const BusinessRulesPanel = ({ domain, api }) => {
    const [domainRules, setDomainRules] = useState([]);
    const [customRules, setCustomRules] = useState([]);
    const [loading, setLoading] = useState(false);
    const [expanded, setExpanded] = useState(true);
    const [showForm, setShowForm] = useState(false);
    const [editingIdx, setEditingIdx] = useState(null); // null = add, number = edit custom index
    const [form, setForm] = useState(emptyRule());
    const [domainMeta, setDomainMeta] = useState({});

    // Fetch rules when domain changes
    const fetchRules = useCallback(() => {
        if (!domain || domain === 'auto') {
            setDomainRules([]);
            setDomainMeta({});
            return;
        }
        setLoading(true);
        fetch(`${api}/domains/${domain}/rules`)
            .then(r => r.json())
            .then(data => {
                setDomainRules(data.rules || []);
                setDomainMeta({ display_name: data.display_name, icon: data.icon });
            })
            .catch(() => setDomainRules([]))
            .finally(() => setLoading(false));
    }, [domain, api]);

    useEffect(() => {
        fetchRules();
        setCustomRules([]);
    }, [fetchRules]);

    if (!domain || domain === 'auto') return null;

    const allRules = [...domainRules, ...customRules];

    // ── Form helpers ────────────────────────────────────────────────────────
    const updateForm = (k, v) => setForm(prev => ({ ...prev, [k]: v }));

    const openAddForm = () => {
        setForm(emptyRule());
        setEditingIdx(null);
        setShowForm(true);
    };

    const openEditForm = (idx) => {
        const rule = customRules[idx];
        setForm({
            column: rule.column || '',
            type: rule.type || 'range',
            min: rule.min ?? '',
            max: rule.max ?? '',
            values: Array.isArray(rule.values) ? rule.values.join(', ') : (rule.values || ''),
            pattern: rule.pattern || '',
            before: rule.before || '',
            severity: rule.severity || 'warning',
            fix: rule.fix || '',
            description: rule.description || '',
        });
        setEditingIdx(idx);
        setShowForm(true);
    };

    const saveRule = () => {
        const rule = { column: form.column.trim(), type: form.type, severity: form.severity };
        if (form.description.trim()) rule.description = form.description.trim();
        if (form.fix) rule.fix = form.fix;

        switch (form.type) {
            case 'range':
                if (form.min !== '') rule.min = Number(form.min);
                if (form.max !== '') rule.max = Number(form.max);
                break;
            case 'enum':
                rule.values = form.values.split(',').map(v => v.trim()).filter(Boolean);
                break;
            case 'regex':
                rule.pattern = form.pattern;
                break;
            case 'date_order':
                rule.before = form.before.trim();
                break;
            default:
                break;
        }

        if (editingIdx !== null) {
            setCustomRules(prev => prev.map((r, i) => i === editingIdx ? rule : r));
        } else {
            setCustomRules(prev => [...prev, rule]);
        }
        setShowForm(false);
        setForm(emptyRule());
        setEditingIdx(null);
    };

    const deleteCustomRule = (idx) => {
        setCustomRules(prev => prev.filter((_, i) => i !== idx));
    };

    const editDomainRule = (idx) => {
        // Copy domain rule to custom rules for editing
        const rule = domainRules[idx];
        const customIdx = customRules.length;
        setCustomRules(prev => [...prev, { ...rule }]);
        // Remove from domain display (it's now a custom override)
        setDomainRules(prev => prev.filter((_, i) => i !== idx));
        openEditForm(customIdx);
    };

    // ── Severity badge ──────────────────────────────────────────────────────
    const SeverityBadge = ({ severity }) => {
        const isError = severity === 'error';
        return (
            <span style={{
                padding: '2px 8px',
                borderRadius: '6px',
                fontSize: '10px',
                fontWeight: 700,
                textTransform: 'uppercase',
                letterSpacing: '0.5px',
                background: isError ? 'rgba(239,68,68,0.12)' : 'rgba(245,158,11,0.12)',
                color: isError ? '#ef4444' : '#f59e0b',
                border: `1px solid ${isError ? 'rgba(239,68,68,0.2)' : 'rgba(245,158,11,0.2)'}`,
            }}>
                {isError ? '🔴' : '🟡'} {severity}
            </span>
        );
    };

    // ── Rule type badge ─────────────────────────────────────────────────────
    const TypeBadge = ({ type }) => {
        const info = RULE_TYPES.find(t => t.value === type) || { icon: '📌', label: type };
        return (
            <span style={{
                padding: '2px 8px',
                borderRadius: '6px',
                fontSize: '10px',
                fontWeight: 600,
                background: 'rgba(99,102,241,0.1)',
                color: '#a5b4fc',
                border: '1px solid rgba(99,102,241,0.15)',
            }}>
                {info.icon} {info.label}
            </span>
        );
    };

    // ── Rule constraint display ─────────────────────────────────────────────
    const ruleConstraint = (rule) => {
        switch (rule.type) {
            case 'range': return `${rule.min ?? '−∞'} → ${rule.max ?? '∞'}`;
            case 'positive': return '> 0';
            case 'not_null': return 'Required';
            case 'enum': return Array.isArray(rule.values) ? rule.values.join(', ') : '';
            case 'regex': return rule.pattern || '';
            case 'date_order': return `before ${rule.before}`;
            default: return '';
        }
    };

    // ── Rule Card ───────────────────────────────────────────────────────────
    const RuleCard = ({ rule, index, isCustom, onEdit, onDelete }) => (
        <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2, delay: index * 0.02 }}
            style={s.ruleCard}
        >
            <div style={s.ruleHeader}>
                <div style={s.ruleColumnName}>{rule.column}</div>
                <div style={s.ruleBadges}>
                    <TypeBadge type={rule.type} />
                    <SeverityBadge severity={rule.severity} />
                    {isCustom && (
                        <span style={s.customBadge}>✨ Custom</span>
                    )}
                </div>
            </div>

            {rule.description && (
                <div style={s.ruleDesc}>{rule.description}</div>
            )}

            <div style={s.ruleFooter}>
                <div style={s.ruleConstraint}>
                    <span style={s.constraintLabel}>Constraint:</span>
                    <span style={s.constraintValue}>{ruleConstraint(rule)}</span>
                    {rule.fix && (
                        <>
                            <span style={s.constraintLabel}>Fix:</span>
                            <span style={s.constraintValue}>{rule.fix}</span>
                        </>
                    )}
                </div>
                <div style={s.ruleActions}>
                    <button style={s.actionBtn} onClick={onEdit} title="Edit rule">✏️</button>
                    {isCustom && (
                        <button style={{ ...s.actionBtn, ...s.deleteBtn }} onClick={onDelete} title="Delete rule">🗑️</button>
                    )}
                </div>
            </div>
        </motion.div>
    );

    // ── Render ──────────────────────────────────────────────────────────────
    return (
        <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.35 }}
            style={s.panel}
        >
            {/* Header */}
            <div style={s.header} onClick={() => setExpanded(e => !e)}>
                <div style={s.headerLeft}>
                    <span style={s.headerIcon}>📜</span>
                    <h3 style={s.headerTitle}>Business Rules</h3>
                    <span style={s.headerMeta}>
                        {domainMeta.icon} {domainMeta.display_name}
                    </span>
                    <span style={s.countBadge}>{allRules.length} rules</span>
                    {customRules.length > 0 && (
                        <span style={s.customCountBadge}>+{customRules.length} custom</span>
                    )}
                </div>
                <span style={{
                    ...s.chevron,
                    transform: expanded ? 'rotate(180deg)' : 'rotate(0deg)',
                }}>▼</span>
            </div>

            <AnimatePresence>
                {expanded && (
                    <motion.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: 'auto' }}
                        exit={{ opacity: 0, height: 0 }}
                        transition={{ duration: 0.25 }}
                    >
                        {/* Action bar */}
                        <div style={s.actionBar}>
                            <button style={s.addBtn} onClick={openAddForm}>
                                <span>＋</span> Add Rule
                            </button>
                            <span style={s.hint}>
                                Custom rules override domain defaults with the same column + type
                            </span>
                        </div>

                        {loading && (
                            <div style={s.loadingBar}>
                                <div style={s.loadingPulse} />
                            </div>
                        )}

                        {/* Add / Edit Form */}
                        <AnimatePresence>
                            {showForm && (
                                <motion.div
                                    initial={{ opacity: 0, height: 0 }}
                                    animate={{ opacity: 1, height: 'auto' }}
                                    exit={{ opacity: 0, height: 0 }}
                                    transition={{ duration: 0.25 }}
                                    style={s.formWrapper}
                                >
                                    <div style={s.formCard}>
                                        <div style={s.formTitle}>
                                            {editingIdx !== null ? '✏️ Edit Rule' : '➕ Add New Rule'}
                                        </div>
                                        <div style={s.formGrid}>
                                            {/* Column */}
                                            <div style={s.formField}>
                                                <label style={s.formLabel}>Column Name</label>
                                                <input
                                                    style={s.formInput}
                                                    value={form.column}
                                                    onChange={e => updateForm('column', e.target.value)}
                                                    placeholder="e.g. credit_score"
                                                />
                                            </div>

                                            {/* Type */}
                                            <div style={s.formField}>
                                                <label style={s.formLabel}>Rule Type</label>
                                                <select
                                                    style={s.formSelect}
                                                    value={form.type}
                                                    onChange={e => updateForm('type', e.target.value)}
                                                >
                                                    {RULE_TYPES.map(t => (
                                                        <option key={t.value} value={t.value}>
                                                            {t.icon} {t.label} — {t.desc}
                                                        </option>
                                                    ))}
                                                </select>
                                            </div>

                                            {/* Conditional fields based on type */}
                                            {form.type === 'range' && (
                                                <>
                                                    <div style={s.formField}>
                                                        <label style={s.formLabel}>Min</label>
                                                        <input
                                                            style={s.formInput}
                                                            type="number"
                                                            value={form.min}
                                                            onChange={e => updateForm('min', e.target.value)}
                                                            placeholder="0"
                                                        />
                                                    </div>
                                                    <div style={s.formField}>
                                                        <label style={s.formLabel}>Max</label>
                                                        <input
                                                            style={s.formInput}
                                                            type="number"
                                                            value={form.max}
                                                            onChange={e => updateForm('max', e.target.value)}
                                                            placeholder="100"
                                                        />
                                                    </div>
                                                </>
                                            )}

                                            {form.type === 'enum' && (
                                                <div style={{ ...s.formField, gridColumn: '1 / -1' }}>
                                                    <label style={s.formLabel}>Allowed Values (comma-separated)</label>
                                                    <input
                                                        style={s.formInput}
                                                        value={form.values}
                                                        onChange={e => updateForm('values', e.target.value)}
                                                        placeholder="Active, Inactive, Closed"
                                                    />
                                                </div>
                                            )}

                                            {form.type === 'regex' && (
                                                <div style={{ ...s.formField, gridColumn: '1 / -1' }}>
                                                    <label style={s.formLabel}>Regex Pattern</label>
                                                    <input
                                                        style={s.formInput}
                                                        value={form.pattern}
                                                        onChange={e => updateForm('pattern', e.target.value)}
                                                        placeholder="^[A-Z]{4}0[A-Z0-9]{6}$"
                                                    />
                                                </div>
                                            )}

                                            {form.type === 'date_order' && (
                                                <div style={s.formField}>
                                                    <label style={s.formLabel}>Must Be Before (column)</label>
                                                    <input
                                                        style={s.formInput}
                                                        value={form.before}
                                                        onChange={e => updateForm('before', e.target.value)}
                                                        placeholder="end_date"
                                                    />
                                                </div>
                                            )}

                                            {/* Severity */}
                                            <div style={s.formField}>
                                                <label style={s.formLabel}>Severity</label>
                                                <select
                                                    style={s.formSelect}
                                                    value={form.severity}
                                                    onChange={e => updateForm('severity', e.target.value)}
                                                >
                                                    {SEVERITIES.map(sv => (
                                                        <option key={sv.value} value={sv.value}>{sv.label}</option>
                                                    ))}
                                                </select>
                                            </div>

                                            {/* Fix Action */}
                                            <div style={s.formField}>
                                                <label style={s.formLabel}>Fix Action</label>
                                                <select
                                                    style={s.formSelect}
                                                    value={form.fix}
                                                    onChange={e => updateForm('fix', e.target.value)}
                                                >
                                                    {FIX_ACTIONS.map(f => (
                                                        <option key={f.value} value={f.value}>{f.label}</option>
                                                    ))}
                                                </select>
                                            </div>

                                            {/* Description */}
                                            <div style={{ ...s.formField, gridColumn: '1 / -1' }}>
                                                <label style={s.formLabel}>Description</label>
                                                <input
                                                    style={s.formInput}
                                                    value={form.description}
                                                    onChange={e => updateForm('description', e.target.value)}
                                                    placeholder="Brief rule description"
                                                />
                                            </div>
                                        </div>

                                        {/* Form buttons */}
                                        <div style={s.formActions}>
                                            <button
                                                style={s.cancelBtn}
                                                onClick={() => { setShowForm(false); setEditingIdx(null); }}
                                            >
                                                Cancel
                                            </button>
                                            <button
                                                style={s.saveBtn}
                                                onClick={saveRule}
                                                disabled={!form.column.trim()}
                                            >
                                                {editingIdx !== null ? 'Update Rule' : 'Add Rule'}
                                            </button>
                                        </div>
                                    </div>
                                </motion.div>
                            )}
                        </AnimatePresence>

                        {/* Rules list */}
                        <div style={s.rulesList}>
                            {/* Domain rules */}
                            {domainRules.length > 0 && (
                                <div style={s.sectionLabel}>
                                    <span style={s.sectionIcon}>🏛️</span>
                                    Domain Rules ({domainRules.length})
                                </div>
                            )}
                            <AnimatePresence>
                                {domainRules.map((rule, i) => (
                                    <RuleCard
                                        key={`domain-${i}-${rule.column}`}
                                        rule={rule}
                                        index={i}
                                        isCustom={false}
                                        onEdit={() => editDomainRule(i)}
                                        onDelete={() => { }}
                                    />
                                ))}
                            </AnimatePresence>

                            {/* Custom rules */}
                            {customRules.length > 0 && (
                                <div style={{ ...s.sectionLabel, marginTop: '16px' }}>
                                    <span style={s.sectionIcon}>✨</span>
                                    Custom Rules ({customRules.length})
                                </div>
                            )}
                            <AnimatePresence>
                                {customRules.map((rule, i) => (
                                    <RuleCard
                                        key={`custom-${i}-${rule.column}`}
                                        rule={rule}
                                        index={i}
                                        isCustom={true}
                                        onEdit={() => openEditForm(i)}
                                        onDelete={() => deleteCustomRule(i)}
                                    />
                                ))}
                            </AnimatePresence>

                            {allRules.length === 0 && !loading && (
                                <div style={s.emptyState}>
                                    <span style={s.emptyIcon}>📭</span>
                                    <span>No rules defined for this domain yet.</span>
                                    <button style={s.addBtn} onClick={openAddForm}>Add your first rule</button>
                                </div>
                            )}
                        </div>
                    </motion.div>
                )}
            </AnimatePresence>
        </motion.div>
    );
};

// ── Styles ───────────────────────────────────────────────────────────────────
const s = {
    panel: {
        marginTop: '16px',
        borderRadius: '16px',
        border: '1px solid rgba(99,102,241,0.12)',
        background: 'linear-gradient(135deg, rgba(17,24,43,0.95), rgba(15,20,38,0.98))',
        overflow: 'hidden',
    },
    header: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '18px 22px',
        cursor: 'pointer',
        userSelect: 'none',
        transition: 'background 0.2s',
    },
    headerLeft: {
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        flexWrap: 'wrap',
    },
    headerIcon: { fontSize: '18px' },
    headerTitle: {
        fontSize: '15px',
        fontWeight: 700,
        color: '#ffffff',
        margin: 0,
    },
    headerMeta: {
        fontSize: '12px',
        color: 'rgba(255,255,255,0.4)',
        fontWeight: 500,
    },
    countBadge: {
        padding: '2px 8px',
        borderRadius: '6px',
        fontSize: '11px',
        fontWeight: 600,
        background: 'rgba(99,102,241,0.12)',
        color: '#a5b4fc',
    },
    customCountBadge: {
        padding: '2px 8px',
        borderRadius: '6px',
        fontSize: '11px',
        fontWeight: 600,
        background: 'rgba(74,222,128,0.1)',
        color: '#4ade80',
    },
    chevron: {
        fontSize: '10px',
        color: 'rgba(255,255,255,0.3)',
        transition: 'transform 0.3s',
    },
    actionBar: {
        display: 'flex',
        alignItems: 'center',
        gap: '14px',
        padding: '0 22px 14px',
        flexWrap: 'wrap',
    },
    addBtn: {
        display: 'inline-flex',
        alignItems: 'center',
        gap: '6px',
        padding: '8px 16px',
        borderRadius: '10px',
        border: '1px solid rgba(99,102,241,0.25)',
        background: 'rgba(99,102,241,0.08)',
        color: '#a5b4fc',
        fontSize: '13px',
        fontWeight: 600,
        cursor: 'pointer',
        fontFamily: 'Inter, sans-serif',
        transition: 'all 0.2s',
    },
    hint: {
        fontSize: '11px',
        color: 'rgba(255,255,255,0.25)',
        fontStyle: 'italic',
    },
    loadingBar: {
        padding: '0 22px 12px',
    },
    loadingPulse: {
        height: '3px',
        borderRadius: '2px',
        background: 'linear-gradient(90deg, transparent, rgba(99,102,241,0.5), transparent)',
        animation: 'pulse 1.5s infinite',
    },
    // ── Form ────────────────────────────────
    formWrapper: {
        overflow: 'hidden',
        padding: '0 22px 16px',
    },
    formCard: {
        padding: '20px',
        borderRadius: '14px',
        background: 'rgba(99,102,241,0.04)',
        border: '1px solid rgba(99,102,241,0.12)',
    },
    formTitle: {
        fontSize: '14px',
        fontWeight: 700,
        color: '#a5b4fc',
        marginBottom: '16px',
    },
    formGrid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
        gap: '12px',
    },
    formField: {},
    formLabel: {
        display: 'block',
        fontSize: '11px',
        fontWeight: 600,
        color: 'rgba(255,255,255,0.45)',
        marginBottom: '5px',
        textTransform: 'uppercase',
        letterSpacing: '0.4px',
    },
    formInput: {
        width: '100%',
        padding: '10px 12px',
        borderRadius: '8px',
        border: '1px solid rgba(255,255,255,0.08)',
        background: '#0f1729',
        color: '#fff',
        fontSize: '13px',
        fontFamily: 'Inter, sans-serif',
        outline: 'none',
        boxSizing: 'border-box',
    },
    formSelect: {
        width: '100%',
        padding: '10px 12px',
        borderRadius: '8px',
        border: '1px solid rgba(255,255,255,0.08)',
        background: '#0f1729',
        color: '#fff',
        fontSize: '13px',
        fontFamily: 'Inter, sans-serif',
        outline: 'none',
        cursor: 'pointer',
        colorScheme: 'dark',
        boxSizing: 'border-box',
    },
    formActions: {
        display: 'flex',
        justifyContent: 'flex-end',
        gap: '10px',
        marginTop: '16px',
    },
    cancelBtn: {
        padding: '8px 20px',
        borderRadius: '8px',
        border: '1px solid rgba(255,255,255,0.08)',
        background: 'transparent',
        color: 'rgba(255,255,255,0.5)',
        fontSize: '13px',
        fontWeight: 600,
        cursor: 'pointer',
        fontFamily: 'Inter, sans-serif',
    },
    saveBtn: {
        padding: '8px 24px',
        borderRadius: '8px',
        border: 'none',
        background: 'linear-gradient(135deg, #6366f1, #8b5cf6)',
        color: '#fff',
        fontSize: '13px',
        fontWeight: 700,
        cursor: 'pointer',
        fontFamily: 'Inter, sans-serif',
        boxShadow: '0 2px 12px rgba(99,102,241,0.25)',
    },
    // ── Rules list ──────────────────────────
    rulesList: {
        padding: '0 22px 20px',
        maxHeight: '480px',
        overflowY: 'auto',
    },
    sectionLabel: {
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        fontSize: '12px',
        fontWeight: 700,
        color: 'rgba(255,255,255,0.35)',
        textTransform: 'uppercase',
        letterSpacing: '0.5px',
        marginBottom: '10px',
    },
    sectionIcon: { fontSize: '14px' },
    ruleCard: {
        padding: '14px 16px',
        borderRadius: '12px',
        border: '1px solid rgba(255,255,255,0.05)',
        background: 'rgba(255,255,255,0.02)',
        marginBottom: '8px',
        transition: 'border-color 0.2s, background 0.2s',
    },
    ruleHeader: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        marginBottom: '6px',
        flexWrap: 'wrap',
        gap: '6px',
    },
    ruleColumnName: {
        fontSize: '14px',
        fontWeight: 700,
        color: '#ffffff',
        fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
    },
    ruleBadges: {
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        flexWrap: 'wrap',
    },
    customBadge: {
        padding: '2px 8px',
        borderRadius: '6px',
        fontSize: '10px',
        fontWeight: 700,
        background: 'rgba(74,222,128,0.1)',
        color: '#4ade80',
        border: '1px solid rgba(74,222,128,0.2)',
    },
    ruleDesc: {
        fontSize: '12px',
        color: 'rgba(255,255,255,0.4)',
        marginBottom: '8px',
        lineHeight: 1.4,
    },
    ruleFooter: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '8px',
    },
    ruleConstraint: {
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        flexWrap: 'wrap',
    },
    constraintLabel: {
        fontSize: '11px',
        color: 'rgba(255,255,255,0.25)',
        fontWeight: 600,
    },
    constraintValue: {
        fontSize: '12px',
        color: 'rgba(255,255,255,0.55)',
        fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
    },
    ruleActions: {
        display: 'flex',
        gap: '4px',
    },
    actionBtn: {
        width: '28px',
        height: '28px',
        borderRadius: '6px',
        border: '1px solid rgba(255,255,255,0.06)',
        background: 'rgba(255,255,255,0.03)',
        cursor: 'pointer',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontSize: '12px',
        transition: 'all 0.2s',
        padding: 0,
    },
    deleteBtn: {
        borderColor: 'rgba(239,68,68,0.15)',
    },
    emptyState: {
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '12px',
        padding: '32px 16px',
        color: 'rgba(255,255,255,0.3)',
        fontSize: '14px',
    },
    emptyIcon: {
        fontSize: '28px',
    },
};

export default BusinessRulesPanel;
