const API_BASE = '';

let mediaRecorder = null;
let audioChunks = [];
let recordedBlob = null;

const ruleTypeDescriptions = {
    keyword: '基于关键词匹配，在关键词前后断句',
    punctuation: '基于标点符号断句',
    mood_word: '基于语气词断句',
    regex: '基于正则表达式匹配断句',
    length: '基于句子长度断句'
};

const ruleTypeLabels = {
    keyword: '关键词',
    punctuation: '标点',
    mood_word: '语气词',
    regex: '正则',
    length: '长度'
};

async function apiRequest(url, options = {}) {
    const response = await fetch(API_BASE + url, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers
        },
        ...options
    });
    return response.json();
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    const toastTitle = document.getElementById('toastTitle');
    const toastMessage = document.getElementById('toastMessage');
    
    const icons = {
        success: { icon: 'bi-check-circle', title: '成功', color: '#198754' },
        error: { icon: 'bi-x-circle', title: '错误', color: '#dc3545' },
        info: { icon: 'bi-info-circle', title: '提示', color: '#0d6efd' },
        warning: { icon: 'bi-exclamation-triangle', title: '警告', color: '#ffc107' }
    };
    
    const config = icons[type] || icons.info;
    toastTitle.innerHTML = `<i class="bi ${config.icon} me-2" style="color: ${config.color}"></i> <strong class="me-auto">${config.title}</strong>`;
    toastMessage.textContent = message;
    
    const toastInstance = new bootstrap.Toast(toast);
    toastInstance.show();
}

async function loadRules() {
    try {
        const result = await apiRequest('/api/rules');
        if (result.success) {
            renderRules(result.rules);
        }
    } catch (error) {
        console.error('Failed to load rules:', error);
    }
}

function renderRules(rules) {
    const rulesList = document.getElementById('rulesList');
    rulesList.innerHTML = '';
    
    rules.sort((a, b) => a.priority - b.priority || a.id - b.id);
    
    rules.forEach(rule => {
        const item = document.createElement('div');
        item.className = `list-group-item rule-item ${rule.enabled ? '' : 'disabled'}`;
        item.innerHTML = `
            <div class="d-flex justify-content-between align-items-start">
                <div class="flex-grow-1">
                    <div class="d-flex align-items-center gap-2 mb-1">
                        <span class="badge rule-badge rule-type-${rule.rule_type}">
                            ${ruleTypeLabels[rule.rule_type] || rule.rule_type}
                        </span>
                        <strong>${rule.name}</strong>
                        ${rule.enabled ? '' : '<span class="badge bg-secondary">已禁用</span>'}
                    </div>
                    <div class="text-muted small">
                        <i class="bi bi-search"></i> ${rule.pattern}
                        ${rule.description ? ` · ${rule.description}` : ''}
                    </div>
                    <div class="text-muted small mt-1">
                        <i class="bi bi-list-ol"></i> 优先级: ${rule.priority} | 
                        <i class="bi bi-sign-turn-${rule.break_position === 'after' ? 'right' : 'left'}"></i> 
                        ${rule.break_position === 'after' ? '匹配后断句' : '匹配前断句'}
                    </div>
                </div>
                <div class="btn-group btn-group-sm ms-2">
                    <button class="btn btn-outline-secondary toggle-rule-btn" data-id="${rule.id}" title="${rule.enabled ? '禁用' : '启用'}">
                        <i class="bi ${rule.enabled ? 'bi-pause' : 'bi-play'}"></i>
                    </button>
                    <button class="btn btn-outline-primary edit-rule-btn" data-id="${rule.id}" title="编辑">
                        <i class="bi bi-pencil"></i>
                    </button>
                    <button class="btn btn-outline-danger delete-rule-btn" data-id="${rule.id}" title="删除">
                        <i class="bi bi-trash"></i>
                    </button>
                </div>
            </div>
        `;
        rulesList.appendChild(item);
    });
    
    document.querySelectorAll('.toggle-rule-btn').forEach(btn => {
        btn.addEventListener('click', () => toggleRule(parseInt(btn.dataset.id)));
    });
    
    document.querySelectorAll('.edit-rule-btn').forEach(btn => {
        btn.addEventListener('click', () => editRule(parseInt(btn.dataset.id)));
    });
    
    document.querySelectorAll('.delete-rule-btn').forEach(btn => {
        btn.addEventListener('click', () => deleteRule(parseInt(btn.dataset.id)));
    });
}

async function toggleRule(ruleId) {
    try {
        const result = await apiRequest(`/api/rules/${ruleId}/toggle`, { method: 'POST' });
        if (result.success) {
            showToast('规则状态已更新', 'success');
            loadRules();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('操作失败', 'error');
    }
}

async function editRule(ruleId) {
    try {
        const result = await apiRequest(`/api/rules/${ruleId}`);
        if (result.success) {
            const rule = result.rule;
            document.getElementById('ruleModalTitle').textContent = '编辑规则';
            document.getElementById('ruleId').value = rule.id;
            document.getElementById('ruleName').value = rule.name;
            document.getElementById('ruleType').value = rule.rule_type;
            document.getElementById('rulePattern').value = rule.pattern;
            document.getElementById('breakPosition').value = rule.break_position;
            document.getElementById('rulePriority').value = rule.priority;
            document.getElementById('ruleDescription').value = rule.description || '';
            
            updateRuleTypeDesc(rule.rule_type);
            
            const modal = new bootstrap.Modal(document.getElementById('ruleModal'));
            modal.show();
        }
    } catch (error) {
        showToast('获取规则信息失败', 'error');
    }
}

async function deleteRule(ruleId) {
    if (!confirm('确定要删除这条规则吗？')) {
        return;
    }
    try {
        const result = await apiRequest(`/api/rules/${ruleId}`, { method: 'DELETE' });
        if (result.success) {
            showToast('规则已删除', 'success');
            loadRules();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('删除失败', 'error');
    }
}

function updateRuleTypeDesc(type) {
    const desc = ruleTypeDescriptions[type] || '';
    document.getElementById('ruleTypeDesc').textContent = desc;
}

async function saveRule() {
    const ruleId = document.getElementById('ruleId').value;
    const data = {
        name: document.getElementById('ruleName').value,
        rule_type: document.getElementById('ruleType').value,
        pattern: document.getElementById('rulePattern').value,
        break_position: document.getElementById('breakPosition').value,
        priority: parseInt(document.getElementById('rulePriority').value),
        description: document.getElementById('ruleDescription').value
    };
    
    try {
        let result;
        if (ruleId) {
            result = await apiRequest(`/api/rules/${ruleId}`, {
                method: 'PUT',
                body: JSON.stringify(data)
            });
        } else {
            result = await apiRequest('/api/rules', {
                method: 'POST',
                body: JSON.stringify(data)
            });
        }
        
        if (result.success) {
            showToast(ruleId ? '规则已更新' : '规则已添加', 'success');
            bootstrap.Modal.getInstance(document.getElementById('ruleModal')).hide();
            document.getElementById('ruleForm').reset();
            document.getElementById('ruleId').value = '';
            loadRules();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('保存失败', 'error');
    }
}

async function resetRules() {
    if (!confirm('确定要重置所有规则吗？')) {
        return;
    }
    try {
        const result = await apiRequest('/api/rules/reset', { method: 'POST' });
        if (result.success) {
            showToast('规则已重置', 'success');
            loadRules();
        }
    } catch (error) {
        showToast('重置失败', 'error');
    }
}

async function segmentText() {
    const text = document.getElementById('inputText').value.trim();
    if (!text) {
        showToast('请输入需要断句的文本', 'warning');
        return;
    }
    
    const usePunctuation = document.getElementById('usePunctuation').checked;
    
    try {
        const result = await apiRequest('/api/segment', {
            method: 'POST',
            body: JSON.stringify({
                text: text,
                use_punctuation: usePunctuation
            })
        });
        
        if (result.success) {
            renderResult(result.result);
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('断句失败', 'error');
    }
}

async function recognizeAudio() {
    const audioFile = document.getElementById('audioFile').files[0];
    const usePunctuation = document.getElementById('usePunctuationAudio').checked;
    const doSegment = document.getElementById('doSegmentAudio').checked;
    
    if (!audioFile && !recordedBlob) {
        showToast('请选择音频文件或进行录音', 'warning');
        return;
    }
    
    const formData = new FormData();
    if (audioFile) {
        formData.append('audio', audioFile);
    } else {
        formData.append('audio', recordedBlob, 'recording.wav');
    }
    formData.append('use_punctuation', usePunctuation);
    formData.append('do_segment', doSegment);
    
    try {
        const response = await fetch(API_BASE + '/api/recognize', {
            method: 'POST',
            body: formData
        });
        const result = await response.json();
        
        if (result.success) {
            if (result.segment_result) {
                renderResult(result.segment_result);
            } else {
                document.getElementById('originalText').textContent = result.text;
                document.getElementById('processedText').textContent = result.processed_text;
                showToast('识别完成', 'success');
            }
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('识别失败', 'error');
    }
}

function renderResult(result) {
    document.getElementById('resultPlaceholder').classList.add('d-none');
    document.getElementById('resultContainer').classList.remove('d-none');
    
    document.getElementById('originalText').textContent = result.original_text;
    document.getElementById('processedText').textContent = result.processed_text;
    document.getElementById('segmentCount').textContent = result.segment_count;
    
    const segmentList = document.getElementById('segmentList');
    segmentList.innerHTML = '';
    
    result.segments.forEach((segment, index) => {
        const item = document.createElement('div');
        item.className = 'list-group-item segment-item';
        item.setAttribute('data-index', index + 1);
        
        let triggeredHtml = '';
        if (segment.triggered_rules.length > 0) {
            triggeredHtml = `
                <div class="mt-2 small text-muted">
                    <i class="bi bi-lightning-charge"></i> 触发规则: 
                    ${segment.triggered_rules.map(r => 
                        `<span class="badge bg-info">${r.rule_name} (匹配: "${r.matched_text}")</span>`
                    ).join(' ')}
                </div>
            `;
        }
        
        item.innerHTML = `
            <div class="fw-medium">${segment.text}</div>
            ${triggeredHtml}
        `;
        segmentList.appendChild(item);
    });
    
    const triggeredRulesList = document.getElementById('triggeredRulesList');
    triggeredRulesList.innerHTML = '';
    
    if (result.all_triggered_rules.length === 0) {
        triggeredRulesList.innerHTML = '<div class="list-group-item text-muted text-center">无触发规则</div>';
    } else {
        result.all_triggered_rules.forEach(rule => {
            const item = document.createElement('div');
            item.className = 'list-group-item triggered-rule';
            item.innerHTML = `
                <div class="d-flex justify-content-between">
                    <div>
                        <span class="badge rule-badge rule-type-${rule.rule_type}">${ruleTypeLabels[rule.rule_type] || rule.rule_type}</span>
                        <strong>${rule.rule_name}</strong>
                    </div>
                    <span class="text-muted small">
                        匹配位置: ${rule.match_start}-${rule.match_end}
                    </span>
                </div>
                <div class="mt-1">
                    模式: <code>${rule.pattern}</code> → 匹配文本: <span class="match-highlight">${rule.matched_text}</span>
                </div>
            `;
            triggeredRulesList.appendChild(item);
        });
    }
    
    document.getElementById('copyResultBtn').disabled = false;
    document.getElementById('clearResultBtn').disabled = false;
    
    showToast('断句完成', 'success');
}

function copyResult() {
    const processedText = document.getElementById('processedText').textContent;
    const segments = Array.from(document.querySelectorAll('#segmentList .fw-medium'))
        .map(el => el.textContent)
        .join('\n');
    
    const textToCopy = `原始文本：
${document.getElementById('originalText').textContent}

处理后文本：
${processedText}

断句结果：
${segments}`;
    
    navigator.clipboard.writeText(textToCopy).then(() => {
        showToast('已复制到剪贴板', 'success');
    }).catch(() => {
        showToast('复制失败', 'error');
    });
}

function clearResult() {
    document.getElementById('resultPlaceholder').classList.remove('d-none');
    document.getElementById('resultContainer').classList.add('d-none');
    document.getElementById('inputText').value = '';
    document.getElementById('audioFile').value = '';
    recordedBlob = null;
    document.getElementById('copyResultBtn').disabled = true;
    document.getElementById('clearResultBtn').disabled = true;
}

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream);
        audioChunks = [];
        
        mediaRecorder.ondataavailable = (event) => {
            audioChunks.push(event.data);
        };
        
        mediaRecorder.onstop = () => {
            recordedBlob = new Blob(audioChunks, { type: 'audio/wav' });
            stream.getTracks().forEach(track => track.stop());
        };
        
        mediaRecorder.start();
        
        document.getElementById('startRecordBtn').classList.add('d-none');
        document.getElementById('stopRecordBtn').classList.remove('d-none');
        document.getElementById('recordingStatus').classList.remove('d-none');
        document.getElementById('recordingStatus').classList.add('recording-active');
        
    } catch (error) {
        showToast('无法访问麦克风', 'error');
    }
}

function stopRecording() {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
        
        document.getElementById('stopRecordBtn').classList.add('d-none');
        document.getElementById('startRecordBtn').classList.remove('d-none');
        document.getElementById('recordingStatus').classList.add('d-none');
        document.getElementById('recordingStatus').classList.remove('recording-active');
    }
}

async function checkHealth() {
    try {
        const result = await apiRequest('/api/health');
        const statusEl = document.getElementById('modelStatus');
        
        if (result.success) {
            let statusHtml = '';
            if (result.asr_model_loaded && result.punc_model_loaded) {
                statusHtml = `<span class="text-success"><i class="bi bi-check-circle"></i> 所有功能已就绪 (${result.rule_enabled_count}条规则)</span>`;
            } else if (result.punc_model_loaded) {
                statusHtml = `<span class="text-warning"><i class="bi bi-exclamation-triangle"></i> 文本断句就绪 (${result.rule_enabled_count}条规则)</span>`;
            } else if (result.asr_model_loaded) {
                statusHtml = `<span class="text-warning"><i class="bi bi-exclamation-triangle"></i> ASR模型就绪 (${result.rule_enabled_count}条规则)</span>`;
            } else {
                statusHtml = `<span class="text-info"><i class="bi bi-info-circle"></i> 规则管理就绪 (${result.rule_enabled_count}条规则) - 如需完整功能请启动时不使用--no-models参数</span>`;
            }
            statusEl.innerHTML = statusHtml;
        }
    } catch (error) {
        console.error('Health check failed:', error);
        document.getElementById('modelStatus').innerHTML = 
            `<span class="text-danger"><i class="bi bi-x-circle"></i> 连接失败</span>`;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    loadRules();
    checkHealth();
    
    document.getElementById('ruleType').addEventListener('change', (e) => {
        updateRuleTypeDesc(e.target.value);
    });
    
    document.getElementById('saveRuleBtn').addEventListener('click', saveRule);
    
    document.getElementById('addRuleBtn').addEventListener('click', () => {
        document.getElementById('ruleModalTitle').textContent = '添加规则';
        document.getElementById('ruleForm').reset();
        document.getElementById('ruleId').value = '';
        updateRuleTypeDesc('keyword');
    });
    
    document.getElementById('resetRulesBtn').addEventListener('click', resetRules);
    
    document.getElementById('segmentBtn').addEventListener('click', segmentText);
    
    document.getElementById('recognizeBtn').addEventListener('click', recognizeAudio);
    
    document.getElementById('startRecordBtn').addEventListener('click', startRecording);
    document.getElementById('stopRecordBtn').addEventListener('click', stopRecording);
    
    document.getElementById('copyResultBtn').addEventListener('click', copyResult);
    document.getElementById('clearResultBtn').addEventListener('click', clearResult);
    
    document.getElementById('ruleModal').addEventListener('hidden.bs.modal', () => {
        document.getElementById('ruleForm').reset();
    });
});
