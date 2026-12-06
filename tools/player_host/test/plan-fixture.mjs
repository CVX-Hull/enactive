import { emptyWorkingState, validateWorkingState } from '../working-state.mjs';

export const item = (ordinal, fields = {}) => ({
  id:`p${ordinal}`, text:`Task ${ordinal}`, status:'parked', recheck_when:'When the next observation arrives',
  stop_when:null, refs:[], ...fields,
});

export const plan = (items = [], fields = {}) => validateWorkingState({
  ...emptyWorkingState(), items, ...fields,
  next_id:Math.max(0, ...[...items, ...fields.recent_closed ?? []].map(row => Number(row.id.slice(1)))) + 1,
});
