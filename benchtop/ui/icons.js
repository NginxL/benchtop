/* Benchtop's icon set. 24px grid, 1.7 stroke, currentColor. Empty-state art is 120px. */
(function () {
  const s = (body, extra = "") =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" ${extra}>${body}</svg>`;

  window.ICONS = {
    mark: `<svg viewBox="0 0 40 40" aria-label="Benchtop">
      <defs>
        <linearGradient id="gm" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7FDCFF"/><stop offset="1" stop-color="#0A84FF"/></linearGradient>
        <radialGradient id="gb" cx=".3" cy=".2" r="1"><stop offset="0" stop-color="#132236"/><stop offset="1" stop-color="#0A0F1A"/></radialGradient>
      </defs>
      <rect x="1" y="1" width="38" height="38" rx="12" fill="url(#gb)" stroke="rgba(95,210,255,.35)"/>
      <path d="M14 29V8H21a5 5 0 0 1 0 10.5H14M21.8 18.5a5.2 5.2 0 0 1 0 10.5H14" fill="none" stroke="url(#gm)" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/><rect x="11" y="32.2" width="19" height="2.6" rx="1.3" fill="#7FDCFF"/>
    </svg>`,

    silence: s(`<path d="M3 10.5v3M6 7.5v9M9 9.5v5"/><path d="M15 9.5v5M18 6v12M21 10.5v3"/><path d="M12 3.5v3M12 10.5v3M12 17.5v3" opacity=".5"/>`),
    vfx: s(`<path d="M4 8V5.5A1.5 1.5 0 0 1 5.5 4H8M16 4h2.5A1.5 1.5 0 0 1 20 5.5V8M20 16v2.5a1.5 1.5 0 0 1-1.5 1.5H16M8 20H5.5A1.5 1.5 0 0 1 4 18.5V16"/><path d="M12 7.2l1.25 3.55L16.8 12l-3.55 1.25L12 16.8l-1.25-3.55L7.2 12l3.55-1.25z" fill="currentColor" stroke="none"/>`),
    deliver: s(`<rect x="2.5" y="6.5" width="11" height="7.5" rx="1.6"/><rect x="15.5" y="3.5" width="6" height="11" rx="1.6"/><rect x="5" y="16.5" width="5" height="5" rx="1.3"/><path d="M13.5 19h7M18 16.5l2.5 2.5-2.5 2.5"/>`),
    color: s(`<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.6"/><path d="M12 3.5v6M19.36 16.25l-5.1-2.95M4.64 16.25l5.1-2.95"/>`),
    doctor: s(`<path d="M10.2 14.6l-1.9 1.9a3.3 3.3 0 0 1-4.7-4.7l2.6-2.6a3.3 3.3 0 0 1 4.7 0"/><path d="M13.8 9.4l1.9-1.9a3.3 3.3 0 0 1 4.7 4.7l-2.6 2.6a3.3 3.3 0 0 1-4.7 0"/><path d="M8.6 12h1.6l1.1-2 1.6 4 1.1-2h1.4"/>`),

    gear: s(`<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>`),
    refresh: s(`<path d="M20 11a8 8 0 0 0-14.5-4.5L4 8"/><path d="M4 3.5V8h4.5"/><path d="M4 13a8 8 0 0 0 14.5 4.5L20 16"/><path d="M20 20.5V16h-4.5"/>`),
    timeline: s(`<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 9h18M8 4v5M8 13h7M6 16.5h10"/>`),
    file: s(`<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>`),
    folder: s(`<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.5h7.5A2.5 2.5 0 0 1 21 10v7.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>`),
    pool: s(`<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>`),
    check: s(`<circle cx="12" cy="12" r="9"/><path d="M8 12.3l2.7 2.7L16.2 9.5"/>`),
    alert: s(`<path d="M10.3 3.9L2.4 17.6A2 2 0 0 0 4.1 20.6h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4.5M12 17h.01"/>`),
    info: s(`<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6h.01"/>`),
    drive: s(`<rect x="3" y="12" width="18" height="7" rx="2"/><path d="M5 12l2.2-6.2A2 2 0 0 1 9.1 4.5h5.8a2 2 0 0 1 1.9 1.3L19 12M7 15.5h.01M10.5 15.5h.01"/>`),
    scan: s(`<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.3-4.3"/>`),
    cut: s(`<circle cx="6" cy="6.5" r="2.5"/><circle cx="6" cy="17.5" r="2.5"/><path d="M8.2 8l11.3 9M8.2 16l11.3-9"/>`),
    spark: s(`<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7z"/>`),
    reveal: s(`<path d="M14 4h6v6"/><path d="M20 4l-9 9"/><path d="M18 14v4.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 18.5v-11A1.5 1.5 0 0 1 5.5 6H10"/>`),
    plus: s(`<path d="M12 5v14M5 12h14"/>`),
    download: s(`<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5"/><path d="M4 18.5h16"/>`),
    link: s(`<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>`),
    close: s(`<path d="M6 6l12 12M18 6L6 18"/>`),
    audio: s(`<path d="M9 18V6l11-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>`),
    image: s(`<rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="M21 16l-5-5-9 9"/>`),
  };

  const art = (body) => `<svg viewBox="0 0 120 120" fill="none">
    <defs><linearGradient id="ga" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7FDCFF"/><stop offset="1" stop-color="#0A84FF"/></linearGradient></defs>${body}</svg>`;

  window.ART = {
    silence: art(`<rect x="10" y="22" width="100" height="76" rx="18" fill="rgba(255,255,255,.03)" stroke="rgba(255,255,255,.08)"/>
      ${[18,26,34,42,50].map((x,i)=>`<rect x="${x}" y="${60-[10,22,14,26,8][i]}" width="4" height="${[20,44,28,52,16][i]}" rx="2" fill="url(#ga)"/>`).join("")}
      <rect x="57" y="34" width="14" height="52" rx="4" fill="rgba(255,92,122,.14)" stroke="rgba(255,92,122,.5)" stroke-dasharray="3 3"/>
      ${[76,84,92,100].map((x,i)=>`<rect x="${x}" y="${60-[18,24,12,6][i]}" width="4" height="${[36,48,24,12][i]}" rx="2" fill="url(#ga)"/>`).join("")}`),
    vfx: art(`<rect x="14" y="26" width="92" height="62" rx="12" fill="rgba(255,255,255,.03)" stroke="rgba(255,255,255,.08)"/>
      <path d="M26 40v-6h6M88 34h6v6M94 74v6h-6M32 80h-6v-6" stroke="url(#ga)" stroke-width="3" stroke-linecap="round"/>
      <path d="M60 42l4 11 11 4-11 4-4 11-4-11-11-4 11-4z" fill="url(#ga)"/>
      <rect x="30" y="94" width="60" height="6" rx="3" fill="rgba(255,255,255,.06)"/><rect x="30" y="94" width="26" height="6" rx="3" fill="url(#ga)"/>`),
    deliver: art(`<rect x="12" y="36" width="56" height="34" rx="7" fill="rgba(255,255,255,.03)" stroke="url(#ga)" stroke-width="2"/>
      <rect x="76" y="20" width="26" height="46" rx="6" fill="rgba(255,255,255,.03)" stroke="rgba(255,255,255,.25)" stroke-width="2"/>
      <rect x="30" y="78" width="26" height="26" rx="6" fill="rgba(255,255,255,.03)" stroke="rgba(255,255,255,.25)" stroke-width="2"/>
      <path d="M66 90h30M88 82l8 8-8 8" stroke="url(#ga)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`),
    color: art(`<circle cx="34" cy="50" r="17" fill="rgba(255,255,255,.03)" stroke="rgba(255,255,255,.22)" stroke-width="2"/>
      <circle cx="60" cy="50" r="17" fill="rgba(255,255,255,.03)" stroke="url(#ga)" stroke-width="2.5"/>
      <circle cx="86" cy="50" r="17" fill="rgba(255,255,255,.03)" stroke="rgba(255,255,255,.22)" stroke-width="2"/>
      <circle cx="64" cy="45" r="3.5" fill="url(#ga)"/>
      ${[0,1,2,3,4].map((i)=>`<rect x="${16+i*18}" y="84" width="14" height="10" rx="3" fill="${i===2?"url(#ga)":"rgba(255,255,255,.06)"}" stroke="rgba(255,255,255,.12)"/>`).join("")}
      <path d="M30 89h4M48 89h4M66 89h4M84 89h4" stroke="rgba(255,255,255,.25)" stroke-width="1.5"/>`),
    doctor: art(`<path d="M50 70l-9 9a14 14 0 0 1-20-20l12-12a14 14 0 0 1 20 0" stroke="rgba(255,255,255,.25)" stroke-width="5" stroke-linecap="round"/>
      <path d="M70 50l9-9a14 14 0 0 1 20 20L87 73a14 14 0 0 1-20 0" stroke="url(#ga)" stroke-width="5" stroke-linecap="round"/>
      <path d="M44 60h8l5-10 7 20 5-10h8" stroke="url(#ga)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`),
  };
})();
