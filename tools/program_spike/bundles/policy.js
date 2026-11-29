import {rules} from './bindings.js';
import {actionStep, changed, signature, yieldStep} from './helpers/screen.js';

export function run(step, exchange) {
    const info = exchange('frame_info');
    if (info.width !== 960 || info.height !== 640) return yieldStep('unrecognized_screen');
    for (const rule of rules) {
        if (signature(exchange, rule.regions)) {
            if (rule.actions.length) {
                const box = rule.regions[0][1];
                if (step.step_index > 0 && changed(exchange, box, 1))
                    return yieldStep('precondition_failed');
                return actionStep(rule.actions, rule.intent);
            }
            return yieldStep('precondition_failed');
        }
    }
    return yieldStep('unrecognized_screen');
}
