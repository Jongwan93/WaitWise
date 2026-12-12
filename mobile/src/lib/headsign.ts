/**
 * TTC headsigns look like "South - 510 Spadina towards Union Station" for
 * buses and streetcars and "Yonge-University Line towards Finch Station" for
 * the subway. Split off the compass direction so it can be shown smaller.
 */
export function splitHeadsign(headsign: string): { direction: string | null; text: string } {
  const match = /^(North|South|East|West)\s+-\s+(.*)$/.exec(headsign);
  return match ? { direction: match[1], text: match[2] } : { direction: null, text: headsign };
}
