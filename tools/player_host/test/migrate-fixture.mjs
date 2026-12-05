// The shared Python fixtures still describe the parent contract. Translate
// their test data at the fixture boundary until the producer migration lands.
export function migrateFixture(value) {
  if (Array.isArray(value)) return value.map(migrateFixture);
  if (!value || typeof value !== 'object') return value;
  const result = Object.fromEntries(Object.entries(value).map(([key, item]) => [key, migrateFixture(item)]));
  if (result.schema === 'delivered-knowledge/5') result.schema = 'delivered-knowledge/6';
  if (Array.isArray(result.order) && result.order.length === 3 && typeof result.order[1] === 'string'
      && /^[0-9]+$/.test(result.order[1])) result.order[1] = Number(result.order[1]);
  return result;
}
