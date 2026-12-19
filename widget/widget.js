// Set this to your deployed DocTranslate backend URL (no trailing slash)
const API_BASE = window.DOCTRANSLATE_API_BASE || 'http://localhost:8001';

document.addEventListener('DOMContentLoaded', () => {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
        window.lucide.createIcons();
    }

    const uploadView = document.getElementById('wUploadView');
    const resultView = document.getElementById('wResultView');
    const dropzone = document.getElementById('wDropzone');
    const fileInput = document.getElementById('wFileInput');
    const progressWrap = document.getElementById('wProgress');
    const progressFill = document.getElementById('wProgressFill');
    const progressText = document.getElementById('wProgressText');
    const resetBtn = document.getElementById('wResetBtn');

    const docTitle = document.getElementById('wDocTitle');
    const copyBtn = document.getElementById('wCopyBtn');
    const dlBtn = document.getElementById('wDlBtn');
    const dlMenu = document.getElementById('wDlMenu');
    const dlOrig = document.getElementById('wDlOrig');
    const dlPdf = document.getElementById('wDlPdf');
    const dlDocx = document.getElementById('wDlDocx');

    const pdfPane = document.getElementById('wPdfPane');
    const pdfFrame = document.getElementById('wPdfFrame');
    const translatedPane = document.getElementById('wTranslatedPane');
    const originalPane = document.getElementById('wOriginalPane');
    const summaryPane = document.getElementById('wSummaryPane');
    const toast = document.getElementById('wToast');

    let currentDoc = null;
    let toastTimer = null;
    const twLiveText = document.getElementById('wTwLiveText');
    let twTimer = null;

    function startTypewriter() {
        if (!twLiveText) return;
        const phrases = [
            'Reading document layout...',
            'Detecting language & script...',
            'Preserving names & tables...',
            'Translating text to English...',
            'Preparing your preview...'
        ];
        let pIdx = 0, cIdx = 0;
        clearInterval(twTimer);
        twTimer = setInterval(() => {
            const phrase = phrases[pIdx];
            cIdx++;
            if (cIdx <= phrase.length) {
                twLiveText.innerHTML = `${phrase.slice(0, cIdx)}<span class="w-tw-cursor">|</span>`;
            } else if (cIdx > phrase.length + 18) {
                pIdx = (pIdx + 1) % phrases.length;
                cIdx = 0;
            }
        }, 45);
    }

    function stopTypewriter() {
        clearInterval(twTimer);
        twTimer = null;
    }

    function showToast(msg) {
        if (!toast) return;
        toast.innerText = msg;
        toast.classList.remove('hidden');
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => toast.classList.add('hidden'), 2600);
    }

    async function uploadFile(files) {
        if (!files || files.length === 0) return;
        const formData = new FormData();
        formData.append('files', files[0]);

        progressWrap.classList.remove('hidden', 'idle');
        progressFill.style.width = '40%';
        progressText.innerText = 'Uploading & detecting language...';
        startTypewriter();

        try {
            progressFill.style.width = '75%';
            progressText.innerText = 'Translating to English...';

            const res = await fetch(`${API_BASE}/api/v1/upload`, { method: 'POST', body: formData });
            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Upload failed');
            }
            const results = await res.json();
            if (!results || results.length === 0) throw new Error('No document returned');

            progressFill.style.width = '100%';
            stopTypewriter();
            showResult(results[0]);
        } catch (err) {
            stopTypewriter();
            showToast(err.message);
        } finally {
            setTimeout(() => {
                stopTypewriter();
                progressWrap.classList.add('idle');
                progressFill.style.width = '0%';
                progressText.innerText = 'Ready to translate';
                if (twLiveText) twLiveText.innerHTML = 'Waiting for a document...<span class="w-tw-cursor">|</span>';
                fileInput.value = '';
            }, 350);
        }
    }

    function showResult(doc) {
        currentDoc = doc;
        uploadView.classList.add('hidden');
        resultView.classList.remove('hidden');
        resetBtn.classList.remove('hidden');

        docTitle.innerText = doc.filename || 'Document';

        const ext = (doc.original_extension || 'pdf').toLowerCase();
        dlOrig.href = `${API_BASE}/api/v1/download/same_format/${doc.id}`;
        dlOrig.innerText = `Original (.${ext})`;
        dlPdf.href = `${API_BASE}/api/v1/download/translated/${doc.id}?format=pdf`;
        dlDocx.href = `${API_BASE}/api/v1/download/translated/${doc.id}?format=docx`;

        const paras = doc.paragraphs || [];
        translatedPane.innerText = paras.map(p => p.translated_text || '').filter(Boolean).join('\n\n') || 'No translation available.';
        originalPane.innerText = paras.map(p => p.text || '').filter(Boolean).join('\n\n') || 'No text extracted.';

        const metaSummary = doc.metadata_json && doc.metadata_json.summary;
        summaryPane.innerText = (metaSummary && metaSummary.trim()) ? metaSummary.trim() : '';

        switchMode('pdf');
        pdfFrame.src = `${API_BASE}/api/v1/preview/pdf/${doc.id}`;
    }

    async function loadSummary() {
        if (!currentDoc) return;
        if (summaryPane.innerText.trim() && summaryPane.innerText !== 'Generating short summary...') return;
        summaryPane.innerText = 'Generating short summary...';
        try {
            const res = await fetch(`${API_BASE}/api/v1/document/${currentDoc.id}/summarize`, { method: 'POST' });
            const data = await res.json();
            summaryPane.innerText = data.summary || 'No summary available.';
        } catch (err) {
            summaryPane.innerText = 'Could not generate summary.';
        }
    }

    function triggerPageTurn(el) {
        if (!el) return;
        el.classList.remove('w-page-turn');
        void el.offsetWidth;
        el.classList.add('w-page-turn');
    }

    function switchMode(mode) {
        document.querySelectorAll('.w-tab').forEach(t => {
            t.classList.toggle('active', t.getAttribute('data-mode') === mode);
        });
        pdfPane.classList.toggle('hidden', mode !== 'pdf');
        translatedPane.classList.toggle('hidden', mode !== 'translated');
        originalPane.classList.toggle('hidden', mode !== 'original');
        summaryPane.classList.toggle('hidden', mode !== 'summary');

        if (mode === 'pdf') triggerPageTurn(pdfPane);
        else if (mode === 'translated') triggerPageTurn(translatedPane);
        else if (mode === 'original') triggerPageTurn(originalPane);
        else if (mode === 'summary') {
            triggerPageTurn(summaryPane);
            loadSummary();
        }
    }

    document.querySelectorAll('.w-tab').forEach(tab => {
        tab.addEventListener('click', () => switchMode(tab.getAttribute('data-mode')));
    });

    fileInput.addEventListener('change', (e) => uploadFile(e.target.files));

    ['dragenter', 'dragover'].forEach(ev => {
        dropzone.addEventListener(ev, (e) => {
            e.preventDefault();
            dropzone.classList.add('drag-over');
        });
    });

    ['dragleave', 'drop'].forEach(ev => {
        dropzone.addEventListener(ev, (e) => {
            e.preventDefault();
            dropzone.classList.remove('drag-over');
        });
    });

    dropzone.addEventListener('drop', (e) => {
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            uploadFile(e.dataTransfer.files);
        }
    });

    document.addEventListener('paste', (e) => {
        const items = e.clipboardData && e.clipboardData.items;
        if (!items) return;
        for (let i = 0; i < items.length; i++) {
            if (items[i].type.startsWith('image/')) {
                const f = items[i].getAsFile();
                if (f) uploadFile([f]);
                break;
            }
        }
    });

    copyBtn.addEventListener('click', () => {
        if (!translatedPane.innerText) return;
        navigator.clipboard.writeText(translatedPane.innerText)
            .then(() => showToast('Translation copied'))
            .catch(() => showToast('Copy failed'));
    });

    dlBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        dlMenu.classList.toggle('hidden');
    });

    document.addEventListener('click', () => dlMenu.classList.add('hidden'));

    resetBtn.addEventListener('click', () => {
        currentDoc = null;
        pdfFrame.src = 'about:blank';
        resultView.classList.add('hidden');
        resetBtn.classList.add('hidden');
        uploadView.classList.remove('hidden');
    });
});
