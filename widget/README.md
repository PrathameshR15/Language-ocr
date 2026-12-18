# DocTranslate Standalone Widget

This folder contains the **fully editable** DocTranslate widget frontend. You can customize the HTML, CSS, branding, and UI freely while connecting to the DocTranslate backend API.

## Files
- `index.html` — Widget markup
- `widget.css` — Styling, colors, and responsive layout
- `widget.js` — Upload, PDF preview, translation views, AI summary, copy & download logic
- `widget-embed.js` — Optional floating bottom-right launcher script

## Setup
1. Open `widget.js` and update line 2 with your backend server URL:
   ```js
   const API_BASE = window.DOCTRANSLATE_API_BASE || 'https://your-server-domain.com';
   ```
2. Host this folder on any static server or embed `index.html` via an `<iframe>`.
3. To use the floating launcher button on any page:
   ```html
   <script src="/path/to/widget-embed.js" data-widget-url="/path/to/index.html"></script>
   ```
