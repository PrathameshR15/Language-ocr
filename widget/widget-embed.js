(function () {
    if (window.__doctranslateWidgetLoaded) return;
    window.__doctranslateWidgetLoaded = true;

    const currentScript = document.currentScript;
    const widgetUrl = currentScript && currentScript.dataset && currentScript.dataset.widgetUrl
        ? currentScript.dataset.widgetUrl
        : './index.html';

    const style = document.createElement('style');
    style.textContent = `
        .dt-widget-fab {
            position: fixed;
            bottom: 20px;
            right: 20px;
            width: 52px;
            height: 52px;
            border-radius: 999px;
            background: #2563EB;
            color: #FFFFFF;
            border: none;
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.35);
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 99998;
            transition: transform 0.15s ease, background-color 0.15s ease;
        }
        .dt-widget-fab:hover {
            background: #1D4ED8;
            transform: translateY(-2px);
        }
        .dt-widget-panel {
            position: fixed;
            bottom: 84px;
            right: 20px;
            width: min(440px, calc(100vw - 24px));
            height: min(620px, calc(100vh - 108px));
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            box-shadow: 0 18px 40px -10px rgba(15, 23, 42, 0.22);
            overflow: hidden;
            z-index: 99999;
            display: none;
        }
        .dt-widget-panel.open {
            display: block;
        }
        .dt-widget-panel iframe {
            width: 100%;
            height: 100%;
            border: none;
        }
    `;
    document.head.appendChild(style);

    const fab = document.createElement('button');
    fab.className = 'dt-widget-fab';
    fab.setAttribute('aria-label', 'Open DocTranslate Widget');
    fab.innerHTML = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/><path d="m22 22-5-10-5 10"/><path d="M14 18h6"/></svg>`;

    const panel = document.createElement('div');
    panel.className = 'dt-widget-panel';
    panel.innerHTML = `<iframe src="${widgetUrl}" title="DocTranslate Widget"></iframe>`;

    fab.addEventListener('click', () => {
        panel.classList.toggle('open');
    });

    document.body.appendChild(panel);
    document.body.appendChild(fab);
})();
