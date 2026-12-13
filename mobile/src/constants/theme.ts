import { Platform } from 'react-native';

export const Colors = {
  light: {
    text: '#111418',
    textSecondary: '#5f6670',
    background: '#f2f2f7',
    card: '#ffffff',
    separator: '#e2e4e8',
    accent: '#0b5cad',
    late: '#c62828',
    warning: '#b26a00',
    early: '#1565c0',
    onTime: '#2e7d32',
    star: '#e0a800',
    starOff: '#b6bcc4',
  },
  dark: {
    text: '#f2f3f5',
    textSecondary: '#a3a9b2',
    background: '#000000',
    card: '#1c1c1e',
    separator: '#2c2e33',
    accent: '#5aa2f0',
    late: '#ff6b6b',
    warning: '#f0a840',
    early: '#6ab0ff',
    onTime: '#5cc46a',
    star: '#f5c542',
    starOff: '#5b6068',
  },
} as const;

export type ThemeColors = (typeof Colors)['light'] | (typeof Colors)['dark'];

// TTC mode colours, used when a route has no colour of its own (most buses)
export const ModeColors = {
  subway: '#f2c200',
  streetcar: '#da291c',
  bus: '#2b6cb0',
  other: '#555b63',
} as const;

export const Spacing = {
  one: 4,
  two: 8,
  three: 12,
  four: 16,
  five: 24,
} as const;

export const Radius = {
  small: 4,
  card: 12,
} as const;

export const MaxContentWidth = 720;

export const Mono = Platform.select({ ios: 'Menlo', default: 'monospace' });
