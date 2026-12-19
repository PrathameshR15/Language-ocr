document.addEventListener('DOMContentLoaded', () => {
    const refreshIcons = () => {
        if (window.lucide && typeof window.lucide.createIcons === 'function') {
            window.lucide.createIcons();
        }
    };

    // Core Elements
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('fileInput');
    const uploadProgress = document.getElementById('uploadProgress');
    const progressFill = document.getElementById('progressFill');
    const progressStatus = document.getElementById('progressStatus');

    const docList = document.getElementById('docList');
    const docCount = document.getElementById('docCount');
    const searchInput = document.getElementById('searchInput');
    const langFilter = document.getElementById('langFilter');

    // Viewer Elements
    const viewerPlaceholder = document.getElementById('viewerPlaceholder');
    const viewerContent = document.getElementById('viewerContent');
    const viewerTitle = document.getElementById('viewerTitle');
    const viewerLangPair = document.getElementById('viewerLangPair');
    const viewerFormatBadge = document.getElementById('viewerFormatBadge');
    const origLangTag = document.getElementById('origLangTag');

    const toggleSummaryBtn = document.getElementById('toggleSummaryBtn');
    const summaryPanel = document.getElementById('summaryPanel');
    const summaryContent = document.getElementById('summaryContent');
    const generateSummaryBtn = document.getElementById('generateSummaryBtn');
    const copySummaryBtn = document.getElementById('copySummaryBtn');
    const closeSummaryBtn = document.getElementById('closeSummaryBtn');

    const copyTranslationBtn = document.getElementById('copyTranslationBtn');
    const downloadMenuBtn = document.getElementById('downloadMenuBtn');
    const downloadMenu = document.getElementById('downloadMenu');
    const dlOriginalFormatBtn = document.getElementById('dlOriginalFormatBtn');
    const dlOriginalFormatText = document.getElementById('dlOriginalFormatText');
    const dlPdfBtn = document.getElementById('dlPdfBtn');
    const dlDocxBtn = document.getElementById('dlDocxBtn');

    const viewerMoreBtn = document.getElementById('viewerMoreBtn');
    const viewerMoreMenu = document.getElementById('viewerMoreMenu');
    const renameHeaderBtn = document.getElementById('renameHeaderBtn');
    const deleteDocBtn = document.getElementById('deleteDocBtn');

    const comparisonGrid = document.getElementById('comparisonGrid');
    const originalTextPanel = document.getElementById('originalTextPanel');
    const translatedTextPanel = document.getElementById('translatedTextPanel');

    // PDF Preview Elements
    const pdfPreviewContainer = document.getElementById('pdfPreviewContainer');
    const pdfPreviewTitle = document.getElementById('pdfPreviewTitle');
    const pdfFullscreenBtn = document.getElementById('pdfFullscreenBtn');
    const pdfOpenNewTabBtn = document.getElementById('pdfOpenNewTabBtn');
    const pdfFrame = document.getElementById('pdfFrame');
    const pdfLoader = document.getElementById('pdfLoader');

    // Modals
    const renameModal = document.getElementById('renameModal');
    const renameInput = document.getElementById('renameInput');
    const saveRenameBtn = document.getElementById('saveRenameBtn');
    const cancelRenameBtn = document.getElementById('cancelRenameBtn');
    const closeRenameModal = document.getElementById('closeRenameModal');

    const settingsBtn = document.getElementById('settingsBtn');
    const settingsModal = document.getElementById('settingsModal');
    const closeSettingsModal = document.getElementById('closeSettingsModal');
    const doneSettingsBtn = document.getElementById('doneSettingsBtn');
    const exportExcelBtn = document.getElementById('exportExcelBtn');
    const deleteAllDocsBtn = document.getElementById('deleteAllDocsBtn');

    const pdfModal = document.getElementById('pdfModal');
    const pdfModalTitle = document.getElementById('pdfModalTitle');
    const pdfModalFrame = document.getElementById('pdfModalFrame');
    const pdfModalNewTabBtn = document.getElementById('pdfModalNewTabBtn');
    const pdfModalDownloadBtn = document.getElementById('pdfModalDownloadBtn');
    const closePdfModal = document.getElementById('closePdfModal');

    const toastContainer = document.getElementById('toastContainer');

    let selectedDocId = null;
    let currentDocData = null;
    let targetDocIdToRename = null;

    refreshIcons();
    // Ephemeral session: clear stored documents on page load/refresh
    fetch('/api/v1/documents', { method: 'DELETE' })
        .catch(() => {})
        .finally(() => fetchDocuments());

    // Dropdown Helper: close all open dropdowns
    function closeAllDropdowns() {
        document.querySelectorAll('.dropdown-menu').forEach(menu => menu.classList.add('hidden'));
    }

    document.addEventListener('click', (e) => {
        if (!e.target.closest('.dropdown')) {
            closeAllDropdowns();
        }
    });

    if (downloadMenuBtn && downloadMenu) {
        downloadMenuBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = downloadMenu.classList.contains('hidden');
            closeAllDropdowns();
            if (isHidden) downloadMenu.classList.remove('hidden');
        });
    }

    if (viewerMoreBtn && viewerMoreMenu) {
        viewerMoreBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = viewerMoreMenu.classList.contains('hidden');
            closeAllDropdowns();
            if (isHidden) viewerMoreMenu.classList.remove('hidden');
        });
    }

    // Search & Language Filter
    [searchInput, langFilter].forEach(el => {
        if (el) {
            el.addEventListener('input', fetchDocuments);
            el.addEventListener('change', fetchDocuments);
        }
    });

    // Typewriter Status Cycler during translation
    const twLiveText = document.getElementById('twLiveText');
    let twTimer = null;
    function startTypewriter() {
        if (!twLiveText) return;
        const phrases = [
            'Reading document layout...',
            'Detecting language & script...',
            'Preserving Indian names & tables...',
            'Translating text into English...',
            'Formatting your final document...'
        ];
        let pIdx = 0, cIdx = 0;
        clearInterval(twTimer);
        twTimer = setInterval(() => {
            const phrase = phrases[pIdx];
            cIdx++;
            if (cIdx <= phrase.length) {
                twLiveText.innerHTML = `${phrase.slice(0, cIdx)}<span class="tw-cursor">|</span>`;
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

    // Shared Upload Handler
    async function uploadFiles(files) {
        if (!files || files.length === 0) return;

        const formData = new FormData();
        for (let i = 0; i < files.length; i++) {
            formData.append('files', files[i]);
        }

        uploadProgress.classList.remove('hidden', 'idle');
        progressFill.style.width = '30%';
        progressStatus.innerText = 'Uploading document & detecting language...';
        startTypewriter();

        try {
            progressFill.style.width = '65%';
            progressStatus.innerText = 'Translating document to English...';

            const response = await fetch('/api/v1/upload', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Upload failed');
            }

            const uploadedResults = await response.json();

            progressFill.style.width = '100%';
            progressStatus.innerText = 'Translation complete';
            stopTypewriter();
            showToast('Document translated successfully.', 'success');

            setTimeout(() => {
                uploadProgress.classList.add('idle');
                progressFill.style.width = '0%';
                progressStatus.innerText = 'Ready — drop a file or image above to start translating';
                if (twLiveText) twLiveText.innerHTML = 'Waiting for a document...<span class="tw-cursor">|</span>';
                fileInput.value = '';

                fetchDocuments().then(() => {
                    if (uploadedResults && uploadedResults.length > 0) {
                        loadDocumentDetail(uploadedResults[0].id);
                    }
                });
            }, 600);
        } catch (error) {
            stopTypewriter();
            showToast('Upload error: ' + error.message, 'error');
            uploadProgress.classList.add('idle');
            progressFill.style.width = '0%';
            progressStatus.innerText = 'Ready — drop a file or image above to start translating';
            if (twLiveText) twLiveText.innerHTML = 'Waiting for a document...<span class="tw-cursor">|</span>';
        }
    }

    if (fileInput) {
        fileInput.addEventListener('change', (e) => {
            uploadFiles(e.target.files);
        });
    }

    async function imageUrlToFile(url) {
        const res = await fetch(url);
        if (!res.ok) throw new Error('Could not fetch dragged image');
        const blob = await res.blob();
        if (!blob.type.startsWith('image/')) {
            throw new Error('Dragged item is not an image');
        }
        const supportedTypes = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/jpg': 'jpg', 'image/tiff': 'tiff' };
        if (supportedTypes[blob.type]) {
            return new File([blob], `dragged_image_${Date.now()}.${supportedTypes[blob.type]}`, { type: blob.type });
        }
        const bitmap = await createImageBitmap(blob);
        const canvas = document.createElement('canvas');
        canvas.width = bitmap.width;
        canvas.height = bitmap.height;
        canvas.getContext('2d').drawImage(bitmap, 0, 0);
        const pngBlob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        return new File([pngBlob], `dragged_image_${Date.now()}.png`, { type: 'image/png' });
    }

    // Drag & Drop (Local Files + Web Images)
    if (dropzone) {
        ['dragenter', 'dragover'].forEach(evtName => {
            dropzone.addEventListener(evtName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.add('drag-over');
            });
        });

        ['dragleave', 'drop'].forEach(evtName => {
            dropzone.addEventListener(evtName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.remove('drag-over');
            });
        });

        dropzone.addEventListener('drop', async (e) => {
            const dt = e.dataTransfer;
            if (!dt) return;

            if (dt.files && dt.files.length > 0) {
                uploadFiles(dt.files);
                return;
            }

            let imgUrl = dt.getData('text/uri-list') || '';
            if (!imgUrl) {
                const html = dt.getData('text/html') || '';
                const match = html.match(/<img[^>]+src=["']([^"']+)["']/i);
                if (match && match[1]) imgUrl = match[1];
            }

            if (imgUrl) {
                try {
                    showToast('Importing dragged image...', 'info');
                    const imgFile = await imageUrlToFile(imgUrl.split('\n')[0].trim());
                    uploadFiles([imgFile]);
                } catch (err) {
                    showToast('Could not import web image (CORS blocked). Save or copy-paste it instead.', 'error');
                }
            }
        });
    }

    // Clipboard Paste (Ctrl+V)
    document.addEventListener('paste', (e) => {
        const items = e.clipboardData && e.clipboardData.items;
        if (!items) return;
        const pastedImages = [];
        for (let i = 0; i < items.length; i++) {
            if (items[i].type.startsWith('image/')) {
                const f = items[i].getAsFile();
                if (f) pastedImages.push(f);
            }
        }
        if (pastedImages.length > 0) {
            uploadFiles(pastedImages);
        }
    });

    // Fetch Documents
    async function fetchDocuments() {
        const query = searchInput ? searchInput.value : '';
        const lang = langFilter ? langFilter.value : 'all';
        const url = `/api/v1/documents?query=${encodeURIComponent(query)}&language=${encodeURIComponent(lang)}`;

        try {
            const res = await fetch(url);
            const data = await res.json();

            const docs = data.documents || [];
            if (docCount) docCount.innerText = data.total || 0;
            renderDocList(docs);

            if (docs.length > 0 && !selectedDocId) {
                loadDocumentDetail(docs[0].id);
            } else if (docs.length === 0) {
                selectedDocId = null;
                currentDocData = null;
                if (viewerPlaceholder) viewerPlaceholder.classList.remove('hidden');
                if (viewerContent) viewerContent.classList.add('hidden');
            }
        } catch (e) {
            console.error('Error fetching documents:', e);
        }
    }

    function escapeHtml(str) {
        return (str || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#039;');
    }

    // Render Document Library List
    function renderDocList(docs) {
        if (!docList) return;
        if (docs.length === 0) {
            docList.innerHTML = `
                <div class="empty-state">
                    <i data-lucide="file-text" class="empty-icon"></i>
                    <p class="empty-title">No documents found</p>
                    <p class="empty-sub">Upload a file above or adjust your search filter.</p>
                </div>`;
            refreshIcons();
            return;
        }

        docList.innerHTML = docs.map(doc => {
            const ext = (doc.original_extension || doc.filename.split('.').pop()).toUpperCase();
            const safeName = escapeHtml(doc.filename);
            return `
            <div class="doc-item ${doc.id === selectedDocId ? 'active' : ''}" data-id="${doc.id}">
                <div class="doc-item-row">
                    <div class="doc-item-title" title="${safeName}">${safeName}</div>
                    <div class="dropdown doc-item-menu-wrap">
                        <button class="btn btn-ghost btn-icon-xs btn-doc-menu" type="button" aria-label="Document actions">
                            <i data-lucide="more-vertical"></i>
                        </button>
                        <div class="dropdown-menu hidden">
                            <button class="dropdown-item btn-rename-item" type="button" data-id="${doc.id}" data-name="${safeName}">
                                <i data-lucide="pencil"></i>
                                <span>Rename</span>
                            </button>
                            <button class="dropdown-item dropdown-item-danger btn-delete-item" type="button" data-id="${doc.id}">
                                <i data-lucide="trash-2"></i>
                                <span>Delete</span>
                            </button>
                        </div>
                    </div>
                </div>
                <div class="doc-item-meta">
                    <span class="lang-badge">${escapeHtml(doc.language)}</span>
                    <span class="format-badge">${escapeHtml(ext)}</span>
                </div>
            </div>`;
        }).join('');

        refreshIcons();

        docList.querySelectorAll('.doc-item').forEach(item => {
            item.addEventListener('click', (e) => {
                if (e.target.closest('.doc-item-menu-wrap')) return;
                loadDocumentDetail(item.getAttribute('data-id'));
            });
        });

        docList.querySelectorAll('.btn-doc-menu').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const menu = btn.nextElementSibling;
                const isHidden = menu.classList.contains('hidden');
                closeAllDropdowns();
                if (isHidden) menu.classList.remove('hidden');
            });
        });

        docList.querySelectorAll('.btn-rename-item').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                closeAllDropdowns();
                openRenameModal(btn.getAttribute('data-id'), btn.getAttribute('data-name'));
            });
        });

        docList.querySelectorAll('.btn-delete-item').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                closeAllDropdowns();
                deleteDocument(btn.getAttribute('data-id'));
            });
        });
    }

    // Load PDF Preview
    function loadPdfPreview(docId) {
        if (!docId || !pdfFrame) return;
        const previewUrl = `/api/v1/preview/pdf/${docId}`;

        if (pdfOpenNewTabBtn) pdfOpenNewTabBtn.href = previewUrl;
        if (currentDocData && currentDocData.filename && pdfPreviewTitle) {
            pdfPreviewTitle.innerText = `${currentDocData.filename} — Translated PDF`;
        }

        if (pdfLoader) pdfLoader.classList.remove('hidden');
        pdfFrame.onload = () => {
            if (pdfLoader) pdfLoader.classList.add('hidden');
        };
        pdfFrame.src = previewUrl;
    }

    // Page Turn Transition Helper
    function triggerPageTurn(el) {
        if (!el) return;
        el.classList.remove('page-turn');
        void el.offsetWidth;
        el.classList.add('page-turn');
    }

    // Switch View Mode
    function switchTab(mode) {
        document.querySelectorAll('.tab-btn').forEach(b => {
            b.classList.toggle('active', b.getAttribute('data-mode') === mode);
        });

        if (mode === 'pdf') {
            if (comparisonGrid) comparisonGrid.classList.add('hidden');
            if (pdfPreviewContainer) {
                pdfPreviewContainer.classList.remove('hidden');
                triggerPageTurn(pdfPreviewContainer);
            }
            if (selectedDocId) loadPdfPreview(selectedDocId);
        } else {
            if (pdfPreviewContainer) pdfPreviewContainer.classList.add('hidden');
            if (comparisonGrid) {
                comparisonGrid.classList.remove('hidden');
                comparisonGrid.className = 'comparison-grid';
                if (mode === 'translated') comparisonGrid.classList.add('mode-translated');
                else if (mode === 'original') comparisonGrid.classList.add('mode-original');
                else comparisonGrid.classList.add('mode-split');
                triggerPageTurn(comparisonGrid);
            }
        }
    }

    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => switchTab(btn.getAttribute('data-mode')));
    });

    // Load Single Document Detail
    async function loadDocumentDetail(docId) {
        selectedDocId = docId;
        document.querySelectorAll('.doc-item').forEach(el => {
            el.classList.toggle('active', el.getAttribute('data-id') === docId);
        });

        try {
            const res = await fetch(`/api/v1/document/${docId}`);
            if (!res.ok) return;

            const doc = await res.json();
            currentDocData = doc;
            const meta = doc.metadata_json || {};

            if (viewerPlaceholder) viewerPlaceholder.classList.add('hidden');
            if (viewerContent) viewerContent.classList.remove('hidden');
            if (viewerTitle) viewerTitle.innerText = doc.filename;

            const extLower = (doc.original_extension || (doc.filename ? doc.filename.split('.').pop() : 'pdf')).toLowerCase();
            if (viewerLangPair) viewerLangPair.innerText = doc.language || 'Auto';
            if (viewerFormatBadge) viewerFormatBadge.innerText = extLower.toUpperCase();
            if (origLangTag) origLangTag.innerText = doc.language || 'Detected';

            // Download dropdown links
            if (dlOriginalFormatBtn) dlOriginalFormatBtn.href = `/api/v1/download/same_format/${docId}`;
            if (dlOriginalFormatText) dlOriginalFormatText.innerText = `Original Format (.${extLower})`;
            if (dlPdfBtn) dlPdfBtn.href = `/api/v1/download/translated/${docId}?format=pdf`;
            if (dlDocxBtn) dlDocxBtn.href = `/api/v1/download/translated/${docId}?format=docx`;

            // Update AI Summary content if panel exists
            if (summaryContent) {
                summaryContent.innerText = (meta.summary && meta.summary.trim())
                    ? meta.summary.trim()
                    : 'Click Regenerate to generate a short AI summary for this document.';
            }

            // Render clean continuous document flow (no paragraph-by-paragraph card boxes)
            const paragraphs = doc.paragraphs || [];
            function formatParagraphsHtml(paras, isTranslated) {
                if (!paras || paras.length === 0) {
                    return `<p class="empty-sub">${isTranslated ? 'No translation available.' : 'No text extracted.'}</p>`;
                }

                const blocks = paras.map(p => {
                    const grid = isTranslated ? (p.translated_table_grid || p.table_grid) : p.table_grid;
                    const txt = isTranslated ? (p.translated_text || '') : (p.text || '');

                    if (grid && Array.isArray(grid) && grid.length > 0) {
                        const tableRows = grid.map((row, rIdx) => {
                            const tag = rIdx === 0 ? 'th' : 'td';
                            const cells = row.map(cell => `<${tag}>${escapeHtml(String(cell || '').trim())}</${tag}>`).join('');
                            return `<tr>${cells}</tr>`;
                        }).join('');

                        return `
                        <div class="table-scroll-wrap doc-table-wrap">
                            <table class="rendered-doc-table">${tableRows}</table>
                        </div>`;
                    } else if (txt.trim().startsWith('|')) {
                        const lines = txt.trim().split('\n').filter(l => l.includes('|') && !l.includes('---'));
                        const tableRows = lines.map((line, rIdx) => {
                            const tag = rIdx === 0 ? 'th' : 'td';
                            const cells = line.split('|').filter((_, idx, arr) => idx > 0 && idx < arr.length - 1)
                                              .map(cell => `<${tag}>${escapeHtml(cell.trim())}</${tag}>`).join('');
                            return `<tr>${cells}</tr>`;
                        }).join('');

                        return `
                        <div class="table-scroll-wrap doc-table-wrap">
                            <table class="rendered-doc-table">${tableRows}</table>
                        </div>`;
                    } else {
                        return `<p class="doc-paragraph">${escapeHtml(txt)}</p>`;
                    }
                }).join('');

                return `<div class="doc-page-sheet">${blocks}</div>`;
            }

            if (originalTextPanel) originalTextPanel.innerHTML = formatParagraphsHtml(paragraphs, false);
            if (translatedTextPanel) translatedTextPanel.innerHTML = formatParagraphsHtml(paragraphs, true);

            const activeTab = document.querySelector('.tab-btn.active');
            if (activeTab && activeTab.getAttribute('data-mode') === 'pdf') {
                loadPdfPreview(docId);
            }
        } catch (e) {
            console.error('Error loading doc detail:', e);
        }
    }

    // Collapsible AI Summary Panel
    async function requestSummary() {
        if (!selectedDocId) return;
        const origHtml = generateSummaryBtn ? generateSummaryBtn.innerHTML : '';
        if (generateSummaryBtn) {
            generateSummaryBtn.disabled = true;
            generateSummaryBtn.innerText = 'Summarizing...';
        }
        if (summaryContent) summaryContent.innerText = 'Generating short AI summary...';
        try {
            const res = await fetch(`/api/v1/document/${selectedDocId}/summarize`, { method: 'POST' });
            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Failed to generate summary');
            }
            const data = await res.json();
            if (summaryContent) summaryContent.innerText = data.summary || 'No summary returned.';
            if (currentDocData && currentDocData.metadata_json) {
                currentDocData.metadata_json.summary = data.summary;
            }
        } catch (err) {
            if (summaryContent) summaryContent.innerText = 'Summary unavailable: ' + err.message;
            showToast('Summary error: ' + err.message, 'error');
        } finally {
            if (generateSummaryBtn) {
                generateSummaryBtn.disabled = false;
                generateSummaryBtn.innerHTML = origHtml;
                refreshIcons();
            }
        }
    }

    if (toggleSummaryBtn && summaryPanel) {
        toggleSummaryBtn.addEventListener('click', () => {
            const willOpen = summaryPanel.classList.contains('hidden');
            summaryPanel.classList.toggle('hidden');
            if (willOpen && currentDocData) {
                const hasSummary = currentDocData.metadata_json && currentDocData.metadata_json.summary && currentDocData.metadata_json.summary.trim();
                if (!hasSummary) {
                    requestSummary();
                }
            }
        });
    }

    if (closeSummaryBtn && summaryPanel) {
        closeSummaryBtn.addEventListener('click', () => summaryPanel.classList.add('hidden'));
    }

    if (generateSummaryBtn) {
        generateSummaryBtn.addEventListener('click', requestSummary);
    }

    if (copySummaryBtn) {
        copySummaryBtn.addEventListener('click', () => {
            if (!summaryContent || !summaryContent.innerText.trim()) return;
            navigator.clipboard.writeText(summaryContent.innerText.trim())
                .then(() => showToast('Summary copied to clipboard.', 'success'))
                .catch(() => showToast('Could not copy summary.', 'error'));
        });
    }

    // Copy Translation
    if (copyTranslationBtn) {
        copyTranslationBtn.addEventListener('click', () => {
            if (!currentDocData || !currentDocData.paragraphs) return;
            const textToCopy = currentDocData.paragraphs.map(p => p.translated_text).filter(Boolean).join('\n\n');
            navigator.clipboard.writeText(textToCopy)
                .then(() => showToast('English translation copied to clipboard.', 'success'))
                .catch(() => showToast('Could not copy text.', 'error'));
        });
    }

    // Fullscreen PDF Modal
    function openPdfModal(docId) {
        if (!docId) return;
        const previewUrl = `/api/v1/preview/pdf/${docId}`;
        const downloadUrl = `/api/v1/download/translated/${docId}?format=pdf`;

        if (pdfModalNewTabBtn) pdfModalNewTabBtn.href = previewUrl;
        if (pdfModalDownloadBtn) pdfModalDownloadBtn.href = downloadUrl;
        if (currentDocData && currentDocData.filename && pdfModalTitle) {
            pdfModalTitle.innerText = currentDocData.filename;
        }
        if (pdfModalFrame) pdfModalFrame.src = previewUrl;
        if (pdfModal) pdfModal.classList.remove('hidden');
    }

    function closePdfModalHandler() {
        if (pdfModal) pdfModal.classList.add('hidden');
        if (pdfModalFrame) pdfModalFrame.src = 'about:blank';
    }

    if (pdfFullscreenBtn) pdfFullscreenBtn.addEventListener('click', () => openPdfModal(selectedDocId));
    if (closePdfModal) closePdfModal.addEventListener('click', closePdfModalHandler);

    // Rename Modal
    function openRenameModal(docId, currentName) {
        targetDocIdToRename = docId;
        if (renameInput) renameInput.value = currentName || '';
        if (renameModal) renameModal.classList.remove('hidden');
        if (renameInput) renameInput.focus();
    }

    function closeRenameModalHandler() {
        if (renameModal) renameModal.classList.add('hidden');
        targetDocIdToRename = null;
    }

    if (renameHeaderBtn) {
        renameHeaderBtn.addEventListener('click', () => {
            closeAllDropdowns();
            if (selectedDocId && currentDocData) {
                openRenameModal(selectedDocId, currentDocData.filename);
            }
        });
    }

    if (closeRenameModal) closeRenameModal.addEventListener('click', closeRenameModalHandler);
    if (cancelRenameBtn) cancelRenameBtn.addEventListener('click', closeRenameModalHandler);

    if (saveRenameBtn) {
        saveRenameBtn.addEventListener('click', async () => {
            const newName = renameInput ? renameInput.value.trim() : '';
            if (!newName || !targetDocIdToRename) return;

            try {
                const res = await fetch(`/api/v1/document/${targetDocIdToRename}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ filename: newName })
                });

                if (!res.ok) throw new Error('Failed to rename document');
                const updatedDoc = await res.json();
                showToast(`Renamed to "${updatedDoc.filename}"`, 'success');
                closeRenameModalHandler();

                await fetchDocuments();
                if (selectedDocId === targetDocIdToRename) {
                    loadDocumentDetail(targetDocIdToRename);
                }
            } catch (err) {
                showToast('Rename error: ' + err.message, 'error');
            }
        });
    }

    // Delete Document
    async function deleteDocument(docId) {
        if (!confirm('Delete this document?')) return;
        try {
            const res = await fetch(`/api/v1/document/${docId}`, { method: 'DELETE' });
            if (!res.ok) throw new Error('Failed to delete document');

            showToast('Document deleted.', 'success');
            if (selectedDocId === docId) {
                selectedDocId = null;
                currentDocData = null;
                if (viewerPlaceholder) viewerPlaceholder.classList.remove('hidden');
                if (viewerContent) viewerContent.classList.add('hidden');
            }
            fetchDocuments();
        } catch (e) {
            showToast('Delete error: ' + e.message, 'error');
        }
    }

    if (deleteDocBtn) {
        deleteDocBtn.addEventListener('click', () => {
            closeAllDropdowns();
            if (selectedDocId) deleteDocument(selectedDocId);
        });
    }

    // Settings Modal
    if (settingsBtn && settingsModal) {
        settingsBtn.addEventListener('click', () => settingsModal.classList.remove('hidden'));
    }
    if (closeSettingsModal && settingsModal) {
        closeSettingsModal.addEventListener('click', () => settingsModal.classList.add('hidden'));
    }
    if (doneSettingsBtn && settingsModal) {
        doneSettingsBtn.addEventListener('click', () => settingsModal.classList.add('hidden'));
    }

    if (exportExcelBtn) {
        exportExcelBtn.addEventListener('click', () => {
            window.location.href = '/api/v1/export/excel';
        });
    }

    if (deleteAllDocsBtn) {
        deleteAllDocsBtn.addEventListener('click', async () => {
            if (!confirm('Delete ALL uploaded documents? This cannot be undone.')) return;
            try {
                const res = await fetch('/api/v1/documents', { method: 'DELETE' });
                if (!res.ok) throw new Error('Failed to delete all documents');
                const data = await res.json();
                showToast(data.message || 'All documents deleted.', 'success');
                selectedDocId = null;
                currentDocData = null;
                if (viewerPlaceholder) viewerPlaceholder.classList.remove('hidden');
                if (viewerContent) viewerContent.classList.add('hidden');
                if (settingsModal) settingsModal.classList.add('hidden');
                fetchDocuments();
            } catch (e) {
                showToast('Delete all error: ' + e.message, 'error');
            }
        });
    }

    // Toast Helper
    function showToast(message, type = 'success') {
        if (!toastContainer) return;
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerText = message;
        toastContainer.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transition = 'opacity 0.25s ease';
            setTimeout(() => toast.remove(), 250);
        }, 3200);
    }
});
