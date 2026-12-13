import type { Arrival } from '@/lib/api';

/** "Due" or "4 min" until the arrival. */
export function minutesLabel(arrival: number, now: number) {
  const minutes = Math.round((arrival - now) / 60);
  return minutes <= 0 ? 'Due' : `${minutes} min`;
}

export type DelayStatus = 'late' | 'early' | 'onTime' | 'timetable' | 'unknown';

/** How the arrival compares with the timetable, rounded to whole minutes. */
export function delayStatus(a: Arrival): { status: DelayStatus; label: string } {
  if (a.source === 'schedule') return { status: 'timetable', label: 'timetable' };
  if (a.delay_seconds === null) return { status: 'unknown', label: '' };
  const minutes = Math.round(a.delay_seconds / 60);
  if (minutes >= 1) return { status: 'late', label: `${minutes} late` };
  if (minutes <= -1) return { status: 'early', label: `${-minutes} early` };
  return { status: 'onTime', label: 'on time' };
}

/** "120 m" or "1.2 km". */
export function distanceLabel(metres: number) {
  return metres < 1000 ? `${metres} m` : `${(metres / 1000).toFixed(1)} km`;
}

/** Toronto day and time of an epoch, e.g. "Mon, Dec 14, 5:00 AM". */
export function dayClockLabel(epoch: number) {
  return new Date(epoch * 1000).toLocaleString('en-US', {
    timeZone: 'America/Toronto',
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

/** Toronto wall-clock time of an epoch, e.g. "14:05:32". */
export function clockLabel(epoch: number) {
  return new Date(epoch * 1000).toLocaleTimeString('en-CA', {
    timeZone: 'America/Toronto',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}
