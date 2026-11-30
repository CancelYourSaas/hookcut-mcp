// The example of the dev-news format: a made-up story (Orbitly and its agent
// Pocketpilot do not exist) that uses every helper once. Every scene starts
// with backdrop() and ends with captions(). Something new comes in about every
// second and a half, and what stays from one scene to the next is drawn again
// with `at: -1`.
import { area, backdrop, bigNumber, captions, followCard, kicker, label, leaderboard, logo, phone, punch, screenCard, stamp, strike } from './format.js';

const APPS = [
  { name: 'Mail', color: '#4c8df6', tag: '3' },
  { name: 'Maps', color: '#33a551' },
  { name: 'Pocketpilot', color: '#1b6fe7', tag: 'ON' },
  { name: 'Notes', color: '#f2a516' },
  { name: 'Camera', color: '#5b667c' },
];

const BOARD = [
  { name: 'Pocketpilot', value: 94.2 },
  { name: 'Rival Agent', value: 88.5 },
  { name: 'DroidBot', value: 81.0 },
  { name: 'ClickMate', value: 70.4 },
  { name: 'TapGPT', value: 58.9 },
];

export default {
  hook(s) {
    const a = area(s);
    backdrop(s, { camera: punch(s, 'inside') });
    logo(s, 'Orbitly', { icon: 'orbit', at: -1, out: '#phone', y: a.at(0.24) });
    kicker(s, 'Just open-sourced', { at: '#kick', out: '#phone', y: a.at(0.6) });
    phone(s, { title: 'Apps', apps: APPS, highlight: 2, at: '#phone', y: a.at(0.56), h: a.h * 0.8 });
    kicker(s, 'Runs on-device', { at: 'lives', y: a.at(0.045) });
    captions(s);
  },

  proof(s) {
    const a = area(s);
    backdrop(s, { camera: [...punch(s, '#num'), ...punch(s, 'of')] });
    label(s, 'Pocketbench test', { at: '#label', y: a.at(0.02) });
    leaderboard(s, { title: 'Pocketbench', subtitle: 'Task success rate, 100 tasks', rows: BOARD, highlight: 0, at: '#board', y: a.at(0.3), highlightAt: '#num' });
    bigNumber(s, 94, { suffix: '%', label: 'Task success rate', at: '#num', y: a.at(0.78), size: 250 });
    captions(s);
  },

  catch(s) {
    const a = area(s);
    backdrop(s, { camera: [...punch(s, 'MIT'), ...punch(s, '#stamp'), ...punch(s, '#tap')] });
    screenCard(s, {
      title: 'Release notes',
      subtitle: 'pocketpilot v1.0',
      rows: [
        { label: 'Runs on the phone', check: true },
        { label: 'MIT licence', check: true },
        { label: 'Works with any agent', check: true },
        { label: 'Scores: self reported', check: true },
      ],
      highlight: 1,
      highlightAt: '#card',
      at: '#card',
      y: a.at(0.3),
      rowH: 70,
    });
    stamp(s, 'Self-\nreported', { at: '#stamp', x: a.cx + a.w * 0.2, y: a.at(0.58) });
    captions(s, { red: ['self reported'] });
  },

  end(s) {
    const a = area(s);
    backdrop(s);
    strike(s, 'Manual\ntesting', { at: '#words', strikeAt: '#over', y: a.at(0.2) });
    followCard(s, { at: '#follow', y: a.at(0.68), tapAt: 'daily' });
    captions(s);
  },
};
