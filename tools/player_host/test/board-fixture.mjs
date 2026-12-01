import { emptyWorkingState, validateWorkingState } from '../working-state.mjs';

export const node = (id, fields = {}) => ({
  id:`b${id}`, rev:1, title:`Work ${id}`, parent:null, join:null, status:'open', band:'committed', group:null,
  after:[], blocker:null, refs:[], retained_after:[], retained_children:[], terminal_cut:null, ...fields,
});

export const board = (nodes = [], fields = {}) => validateWorkingState({
  ...emptyWorkingState(), next_id:Math.max(0, ...nodes.map(node => Number(node.id.slice(1)))) + 1,
  nodes, ...fields,
});

export const add = (temp, fields = {}) => ({
  op:'add', temp, title:`Work ${temp}`, parent:null, join:null, status:'open', band:'committed', group:null,
  after:[], blocker:null, refs:[], ...fields,
});

export const versionIn = payload => {
  for (const message of [...payload.messages].reverse()) {
    const text = typeof message.content === 'string' ? message.content
      : (message.content ?? []).filter(part => part.type === 'text').map(part => part.text).join('');
    for (const line of text.split('\n').reverse()) {
      try {
        const parsed = JSON.parse(line.replace(/^Strategic Board \(fallible, no authority\): /, ''));
        if (parsed.strategic_board) return parsed.strategic_board.version;
        if (line.startsWith('Strategic Board ')) return parsed.version;
      } catch {}
    }
  }
  throw new Error('No visible Board in the fixture payload');
};
