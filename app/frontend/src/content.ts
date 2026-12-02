// The site's explanations. Numbers are not written here: pages read them from results/.

export const EXPERIMENTS: Record<string, { short: string; topic: string; question: string; finding: string; why: string }> = {
  X1: {
    short: 'Column order',
    topic: 'B+-tree indexing',
    question: 'Which column should an index start with?',
    finding: 'The one you filter on. The primary key starts with raceid, so it can’t look up a driver.',
    why: 'A B+-tree is sorted by its first column.',
  },
  X2: {
    short: 'Hash or B+-tree',
    topic: 'Hash indexing',
    question: 'When is a hash index worth it?',
    finding: 'Not here. It only finds exact values, no faster than a B+-tree, and it is larger.',
    why: 'Hashing scatters neighbouring values, so ranges and sorting get no help.',
  },
  X3: {
    short: 'Dense or sparse',
    topic: 'Dense and sparse indexes',
    question: 'How small can an index be and still work?',
    finding: 'BRIN is thousands of times smaller, and it keeps up with the B+-tree on long time ranges.',
    why: 'A B+-tree has an entry for every row. BRIN keeps only the first and last time of each block range.',
  },
  X4: {
    short: 'Physical order',
    topic: 'Sparse indexes need sorted data',
    question: 'What if the table isn’t stored in time order?',
    finding: 'BRIN stops working. Forced to use it on shuffled rows, PostgreSQL reads the whole table.',
    why: 'Every block range now spans most of the season, so none can be skipped.',
  },
  X5: {
    short: 'Window functions',
    topic: 'Query optimization',
    question: 'How much work can an index save a window query?',
    finding: 'The right index removes the sort, then the table reads.',
    why: 'Its rows are already in window order, and it holds every column the query needs.',
  },
}

export const STYLES: Record<string, string> = {
  lookup: 'Lap times by driver, by race, or by both.',
  hash: 'An exact lap time, a range, or the ten fastest.',
  time: 'Average speed during the Monaco Grand Prix, from 8.9 million samples.',
  window: 'Change from the previous lap and a 5-lap average, over one driver’s career.',
  join: 'Races joined to lap times, with each join algorithm forced in turn.',
  view: 'The v_driver_career view, which joins drivers, results and races.',
}

export const SCENES: Record<number, string> = {
  1: 'Both users query all the telemetry at once. Then one tries to delete race data.',
  2: 'Bob reads a row that Alice has changed but not committed.',
  3: 'Both add points to the same driver, first without a lock, then with one.',
  4: 'Each user locks a row, then asks for the other’s.',
}

// The short version of docs/ethics.md.
export const LIMITS = [
  'Telemetry is generated from real lap times, so no test uses it.',
  'Lap times start in 1996 and pit stops in 2011.',
  'A win was worth 8 points in 1950 and 25 in 2023, so career points don’t compare across eras.',
  '103 of the 158 American drivers only ever raced the Indianapolis 500.',
  'Pit-lane time includes the drive through and any waiting. It isn’t a crew’s speed.',
  'The benchmarks ran on one computer, and “can’t tell apart” doesn’t mean equal.',
]
