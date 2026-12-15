const Svg = ({ children, size = 20 }: { children: React.ReactNode; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

export const Play = ({ size = 20 }) => <Svg size={size}><path d="M7 4.5v15l12.5-7.5z" fill="currentColor" /></Svg>;
export const Pause = ({ size = 20 }) => (
  <Svg size={size}>
    <rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" />
    <rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" />
  </Svg>
);
export const Next = () => <Svg><path d="M5 5v14l10-7z" fill="currentColor" /><path d="M19 5v14" /></Svg>;
export const Prev = () => <Svg><path d="M19 5v14L9 12z" fill="currentColor" /><path d="M5 5v14" /></Svg>;
export const Search = () => <Svg><circle cx="11" cy="11" r="6.5" /><path d="m20 20-4.2-4.2" /></Svg>;
export const Close = ({ size = 20 }) => <Svg size={size}><path d="M6 6l12 12M18 6L6 18" /></Svg>;
export const Plus = ({ size = 20 }) => <Svg size={size}><path d="M12 5v14M5 12h14" /></Svg>;
export const Out = ({ size = 18 }) => <Svg size={size}><path d="M8 16 17 7M9.5 7H17v7.5" /></Svg>;
export const Thumb = ({ down = false }) => (
  <Svg size={18}>
    <g transform={down ? "rotate(180 12 12)" : undefined}>
      <path d="M7.500 10.500 11 3.500c1.500 0 2.600 1.100 2.600 2.600V9.500h4.700a2 2 0 0 1 2 2.300l-1.100 6.500a2 2 0 0 1-2 1.700H7.500z" />
      <path d="M7.500 10.500H4V20h3.500" />
    </g>
  </Svg>
);
export const YouTube = ({ size = 18 }) => (
  <Svg size={size}><rect x="2.500" y="5.500" width="19" height="13" rx="3.500" /><path d="m10.300 9.300 4.600 2.700-4.600 2.700z" fill="currentColor" /></Svg>
);
export const More = () => (
  <Svg>{[5, 12, 19].map((x) => <circle key={x} cx={x} cy="12" r="1.300" fill="currentColor" />)}</Svg>
);
/** Plant this song as the new seed. */
export const Sprout = ({ size = 18 }) => (
  <Svg size={size}>
    <path d="M12 20v-8" />
    <path d="M12 12c0-4 2.5-6.5 7-7 0 4.500-2.500 7-7 7Z" />
    <path d="M12 14.500c0-3-2-5-6-5.500 0 3.500 2 5.500 6 5.500Z" />
  </Svg>
);
export const Ripple = () => (
  <Svg><path d="M2 12c2.500-5 4.500-5 6.700 0s4.200 5 6.600 0 4.200-5 6.700 0" /></Svg>
);
export const Sound = ({ level }: { level: number }) => (
  <Svg>
    <path d="M4 9.5v5h3.5L12 18.500v-13L7.500 9.500z" fill="currentColor" />
    {level === 0 ? <path d="m16 9.500 5 5m0-5-5 5" /> : <path d="M15.500 9a4.200 4.200 0 0 1 0 6" />}
    {level > 0.5 && <path d="M18 6.500a7.800 7.800 0 0 1 0 11" />}
  </Svg>
);
