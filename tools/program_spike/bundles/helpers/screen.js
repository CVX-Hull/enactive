export function signature(exchange, regions) {
    for (const [name, box, minimum] of regions) {
        if (exchange('match', ...box, name).score < minimum) return false;
    }
    return true;
}

export function changed(exchange, box, minimum) {
    return exchange('region_diff', ...box) >= minimum;
}

export function yieldStep(reason) {
    return {schema: 'program-step-output/1', kind: 'yield', reason_code: reason,
            detail: reason.replaceAll('_', ' '), emissions: {intent: 'Return control'}};
}

export function actionStep(actions, intent) {
    return {schema: 'program-step-output/1', kind: 'actions', actions,
            source_id: null, declared_risks: actions.map(() => 'high'),
            emissions: {intent}, state: null};
}
