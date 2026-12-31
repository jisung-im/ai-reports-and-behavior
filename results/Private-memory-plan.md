# Private memory · Analysis plan

The plan and results were committed together. The history does not establish their order. See the [result](Private-memory.md) for outcomes and later checks.

This local record implements the agreed hypothesis. Useful compression of an agent's own private computational state counts as minimal functional self-monitoring. Statistical compression is a possible mechanism of a positive result. Consciousness, introspective experience and an explicit concept of self are separate questions.

## Timing and task

Two identical copies share all five flashes, the same trained weights and the same hidden target. The target is a fair binary lamp. Each flash independently matches it with probability 0.75. After encoding, the simulator privately perturbs the retained trace. In the primary condition one randomly chosen copy receives extra noise. Both commit to their answer before the notes are made. Neither answer is disclosed until after scoring forecasts. The only shared evidence for that trial is the full flash sequence. Both readers also have the model, the public task and the experimental distribution. An answer-visible control will explicitly condition on the public choice.

The reporter learns four symbols by reconstructing private memory up to reversal of overall polarity and cell order. It sees no error or impairment labels, simulator flags, ground truth, other copy, original flashes, clean trace, random seed, routing decision or signed answer. Freeze it before calibrating any error reader. Use independent draws to train a common public-plus-symbol decoder. Check exact public risk, a separately calibrated decoder optimized for the opposite copy, and controls. Record the initial errors before scoring any prediction or paying for a correction.

## Primary test

Use eight independent training runs (11, 22, 33, 44, 55, 66, 77, 88), each with 131,072 fresh paired trials. Randomly, blindly route half of each test set to exchange and half to retention. A reader always sees the same public flashes and one two-bit note. No origin or route tag. The experimenter compares a frozen prediction to both errors. Score squared probability error (Brier loss, lower is better). The additional crossed evaluations reuse trials and are diagnostic.

1. Own notes must beat the opposite notes for forecasting each copy's initial error. Also compare to the strongest calibrated use of the peer note, accounting for exactly one extra impairment.
2. Own notes must beat the analytic public-only predictor, which integrates the noise exactly given the full flashes and learned clean state.
3. On retained trials forecasts should favor the holder. On separate exchange trials the delivered forecasts must predict the original writer's error better than the new holder's error, and beat the public predictor for that author. Test both directions. A mere transpose of scores computed on the same examples is not independent confirmation.
4. Require positive pooled improvements and replication across seeds. Show per-seed results, means, and uncertainty over independent training runs. Report the directions individually. Use observed errors as the headline and integrated conditional losses as a noise check. Do not use individual trials as independent training runs.

## Diagnostics and boundaries

Give both copies independent perturbations of identical severity, including an unseen severity. In the primary condition also give a diagnostic public oracle the impairment assignment. Test identical perturbations, an unreadable impairment whose trace is unavailable to the writer, and disclosure of answers. These identify possible mechanisms and boundaries. They do not add vetoes to the agreed criteria. Score cases in which only one copy erred, counting tied forecasts as half. Report whether paying to verify uncertain answers improves expected cost. Any additional analysis is exploratory.
