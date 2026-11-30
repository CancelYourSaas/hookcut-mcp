// The example: "Polling is dying", about a made-up tool called Zorbit. Nothing in
// it is real. It uses every helper of format.js once, in the order of a short:
// hook, a problem scene, the answer, the results and the follow card.
import { ground, headline, kicker, chapters, darkCard, codeCard, nodes, bigNumber, logoTiles, cursor, tag, followCard, lay } from './format.js';

// Your channel, for the follow card. Empty means the card shows no name row.
const CHANNEL = { name: '', handle: '' };
const CHAPTERS = ['THE WALL', 'CODE MODE', 'RESULTS'];

export default {
  // Frame 0: the hook headline and the main object are already there (at: -1).
  hook(s) {
    const L = lay(s);
    ground(s);
    kicker(s, 'BREAKING', { at: -1 });
    headline(s, 'Polling is', 'dying.', { tone: 'bad', at: -1, out: '#tool' });
    headline(s, 'Meet', 'Zorbit.', { tone: 'good', at: '#tool', out: '#flat' });
    headline(s, 'Polling', 'flatlined.', { tone: 'bad', at: '#flat' });
    darkCard(s, {
      title: 'Polling', subtitle: 'ask the server again', icon: 'refresh-cw', status: 'critical',
      tone: 'bad', chart: 'flatline', chartAt: -1, flatAt: '#flat',
      number: { from: 128, to: 0, label: 'requests / sec', at: '#flat' },
    });
    // The arrow glides to the card, clicks, and drops a tag.
    tag(s, '→ replacing it?', { x: L.right - 260, y: L.zoneTop + 518, at: s.mark('rep') + 0.75 });
    cursor(s, [
      { at: '#tool', x: L.left + 60, y: L.zoneTop + 580 },
      { at: '#rep', x: L.right - 470, y: L.zoneTop + 505, dur: 0.8 },
      { at: s.mark('rep') + 0.75, click: true },
    ]);
  },

  wall(s) {
    const L = lay(s);
    ground(s);
    chapters(s, 1, CHAPTERS);
    headline(s, 'Ask the server,', 'again.', { tone: 'bad', at: -1, out: '#burn' });
    headline(s, 'Every poll', 'burns time.', { tone: 'bad', at: '#burn' });
    tag(s, '2,500 calls', { x: L.cx, y: L.zoneTop + L.zoneH * 0.42, at: '2,500', out: '#loop' });
    tag(s, '→ every hour', { x: L.cx, y: L.zoneTop + L.zoneH * 0.52, at: 'hour', out: '#loop' });
    tag(s, '→ wasted', { x: L.cx, y: L.zoneTop + L.zoneH * 0.92, at: 'time' });
    nodes(s, [
      { id: 'agent', label: 'Agent', icon: 'bot', x: 0.2, y: 0.22, at: -1 },
      { id: 'server', label: 'Server', icon: 'server', x: 0.8, y: 0.22, at: 'server' },
      { id: 'wait', label: 'Waiting', icon: 'clock', x: 0.5, y: 0.7, at: '#loop', color: '#e75151' },
    ], [
      { from: 'agent', to: 'server', at: 'server' },
      { from: 'server', to: 'wait', at: '#loop' },
      { from: 'wait', to: 'agent', at: '#burn' },
    ]);
  },

  code(s) {
    ground(s);
    chapters(s, 2, CHAPTERS);
    headline(s, 'Let the agent', 'write code.', { tone: 'good', at: -1, out: '#done' });
    headline(s, 'One request.', 'Done.', { tone: 'good', at: '#done' });
    codeCard(s, {
      label: 'sandbox', at: '#new',
      lines: [
        { text: '// the agent writes this', at: '#new' },
        { text: 'run(zorbit.orders.latest())', at: '#one', tick: true },
        { text: 'return only what matters', at: '#run', tick: true },
      ],
      highlight: { line: 1, token: 'zorbit.orders', at: '#run' },
    });
  },

  close(s) {
    ground(s);
    chapters(s, 3, CHAPTERS, { out: '#follow' });
    headline(s, 'Same job.', 'Less work.', { tone: 'good', at: -1, out: '#tiles' });
    bigNumber(s, '80×', 'faster', { tone: 'good', at: '#big', out: '#tiles' });
    headline(s, 'Any agent.', 'Any model.', { tone: 'good', at: '#tiles', out: '#follow' });
    logoTiles(s, [
      { icon: 'bot', label: 'agent' },
      { icon: 'terminal', label: 'cli' },
      { icon: 'code-xml', label: 'ide' },
      { icon: 'app-window', label: 'app' },
    ], { at: '#tiles', out: '#follow' });
    followCard(s, { ...CHANNEL, at: '#follow', at2: 'daily' });
  },
};
