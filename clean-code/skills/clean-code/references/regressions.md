# Establish a regression

Choose one supported input and one observable outcome. Hold dependencies
and initial state fixed. Obtain three facts independently.

1. Follow the original code, including early exits, ordering and side effects.
   Never fill in an unknown original result with the intended behavior.
2. Apply only the suspected edit. Follow the same input through the consumer.
   Verify the proposed witness actually produces both reported outcomes.
3. Consult the contract. Identify who is newly harmed. An unchanged failure
   predates this edit. A change toward the required outcome can be a fix.

Trace aliases, value types, exceptions, ties and boundary inputs where
relevant. A new container can share mutable elements. Discard suspicions
that disappear before any observer sees a difference.

Test a neighboring case that could disprove the finding. Check the full
diff separately for cancellation and interaction. If only a combination
causes harm, isolate the smallest combination and attribute it together.
Keep uncertainty explicit when evidence is missing. Distinguish a traced
prediction from an actual execution.
