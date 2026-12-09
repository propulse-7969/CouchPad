// The app's icon family: 24-unit grid, 2px round strokes, drawn in SVG (never Unicode glyphs).
const Svg = ({children, label, className = 'icon', viewBox = '0 0 24 24'}) => (
  <svg className={className} viewBox={viewBox} aria-hidden={label ? undefined : true} role={label ? 'img' : undefined}
       aria-label={label}>{children}</svg>
);

export function Couch({className = 'mark'}) {
  return (
    <svg className={className} viewBox="0 0 32 22" aria-hidden="true">
      <defs>
        <clipPath id="couch-shape"><rect x="8.5" y="2" width="15" height="11" rx="3" /><rect x="1" y="8.8" width="6" height="10.2" rx="2.4" /><rect x="25" y="8.8" width="6" height="10.2" rx="2.4" /><rect x="6" y="12.2" width="20" height="6.8" rx="1" /></clipPath>
      </defs>
      <g clipPath="url(#couch-shape)" stroke="none">
        <rect y="2" width="32" height="2.7" fill="#e4572e" /><rect y="5.4" width="32" height="2.7" fill="#f3a712" />
        <rect y="8.8" width="32" height="2.7" fill="#29a36a" /><rect y="12.2" width="32" height="2.7" fill="#2e6fd8" />
        <rect y="15.6" width="32" height="3.4" fill="#8a4fd1" />
      </g>
      <rect x="3" y="19" width="2" height="2.5" rx=".6" fill="#8a4fd1" stroke="none" />
      <rect x="27" y="19" width="2" height="2.5" rx=".6" fill="#8a4fd1" stroke="none" />
    </svg>
  );
}

export const Download = () => <Svg><path d="M12 4v11M7 10.5l5 5 5-5M5 19.5h14" /></Svg>;
export const Arrow = () => <Svg><path d="M5 12h14M13 6l6 6-6 6" /></Svg>;
export const Sun = () => <Svg><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" /></Svg>;
export const Moon = () => <Svg><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" /></Svg>;
export const Bolt = () => <Svg><path d="M13 2.5 5 13.5h6l-1 8 8-11h-6z" /></Svg>;
export const Vibrate = () => <Svg><rect x="8" y="3.5" width="8" height="17" rx="1.8" /><path d="M4.5 8v8M1.5 10v4M19.5 8v8M22.5 10v4" /></Svg>;
export const Code = () => <Svg><path d="M8.5 7 3.5 12l5 5M15.5 7l5 5-5 5M13.5 4.5l-3 15" /></Svg>;
export const Hotspot = () => <Svg><circle cx="12" cy="13" r="1.6" className="fill" /><path d="M8.6 16.4a4.8 4.8 0 0 1 0-6.8M15.4 9.6a4.8 4.8 0 0 1 0 6.8M5.8 19.2a8.8 8.8 0 0 1 0-12.4M18.2 6.8a8.8 8.8 0 0 1 0 12.4" /></Svg>;
export const Lock = () => <Svg><rect x="5" y="10.5" width="14" height="10" rx="2" /><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5M12 14.5v2" /></Svg>;
export const Refresh = () => <Svg><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3" /><path d="M19.5 4.5v4h-4" /></Svg>;
export const Phone = () => <Svg><rect x="6.5" y="2.5" width="11" height="19" rx="2.2" /><path d="M10.5 18.5h3" /></Svg>;
export const Mail = () => <Svg><rect x="3" y="5.5" width="18" height="13" rx="2" /><path d="M3.5 7l8.5 6.5L20.5 7" /></Svg>;
export const Check = () => <Svg><path d="M5 12.5l4.5 4.5L19 7.5" /></Svg>;
export const Cross = () => <Svg><path d="M6.5 6.5l11 11M17.5 6.5l-11 11" /></Svg>;
export const Play = () => <Svg viewBox="0 0 26 24"><path className="fill" d="M3 5v14l9.5-7z" /><path d="M17 5.5v13M22 5.5v13" /></Svg>;
export const Back = () => <Svg><path d="M8.5 4.5 4 8.5l4.5 4" /><path d="M4.5 8.5H14a5.5 5.5 0 0 1 0 11h-3.5" /></Svg>;
export const Forward = () => <Svg><path d="M15.5 4.5 20 8.5l-4.5 4" /><path d="M19.5 8.5H10a5.5 5.5 0 0 0 0 11h3.5" /></Svg>;
export const Minus = () => <Svg><path d="M6 12h12" /></Svg>;
export const Plus = () => <Svg><path d="M6 12h12M12 6v12" /></Svg>;
export const Mute = () => <Svg><path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z" /><path d="M16 9.5l5 5M21 9.5l-5 5" /></Svg>;
export const Prev = () => <Svg><path d="M6 5.5v13" /><path className="fill" d="M18.5 5.5v13L9 12z" /></Svg>;
export const Next = () => <Svg><path d="M18 5.5v13" /><path className="fill" d="M5.5 5.5v13L15 12z" /></Svg>;
export const Chevron = () => <Svg viewBox="0 0 12 12"><path d="M3 7.5 6 4.5l3 3" /></Svg>;
export const ZoomOut = () => <Svg><circle cx="10.5" cy="10.5" r="6" /><path d="M15 15l5 5M8 10.5h5" /></Svg>;
export const ZoomIn = () => <Svg><circle cx="10.5" cy="10.5" r="6" /><path d="M15 15l5 5M8 10.5h5M10.5 8v5" /></Svg>;

// Brand marks, filled, for the links to GitHub and LinkedIn.
export const GitHub = () => (
  <svg className="icon brand" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" stroke="none" d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.42-2.69 5.39-5.26 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5z" /></svg>
);
export const LinkedIn = () => (
  <svg className="icon brand" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" stroke="none" d="M20.45 20.45h-3.56v-5.57c0-1.33-.03-3.04-1.85-3.04-1.86 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z" /></svg>
);
