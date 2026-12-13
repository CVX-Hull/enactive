import { emptyWorkingState, validateWorkingState } from '../working-state.mjs';

export const item = (ordinal, {status = 'parked', ...fields} = {}) => ({
  id:`p${ordinal}`, text:`Task ${ordinal}`, status,
  ready_when:status === 'parked' ? 'When the next observation arrives' : null, abandon_when:null,
  parked_at_cut:status === 'parked' ? 0 : null, progress:{decisions:0, rewrites:0, cuts:0}, refs:[], ...fields,
});

export const plan = (items = [], fields = {}) => validateWorkingState({
  ...emptyWorkingState(), items, ...fields,
  next_id:Math.max(0, ...[...items, ...fields.recent_closed ?? []].map(row => Number(row.id.slice(1)))) + 1,
});
