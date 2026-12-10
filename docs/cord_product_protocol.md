# Can printed unit prices make receipt review cheaper?

The previous CORD-v2 test saved 13 of 218 thousands-digit checks with every
evaluable receipt exact when both totals agreed and the annotations showed no
adjustment. Trusting the subtotal alone saved 58 checks and produced a wrong
price list. The next target is at least 25% fewer checks than reading every
masked digit and zero wrong price lists on the pinned 800-receipt train split.
We use that split for evaluation and fit no model on it. The prior wake used
validation and test. Freeze this policy before reading train.

Evaluate one masked thousands digit per eligible top-level line amount, with
the same exclusions and digit bounds as the earlier trial. Try quantity times
unit price if both are parseable and no line or child adjustment is annotated.
Only use the product if it agrees with every visible digit and the amount's
length. Charge one check for each masked digit a simulated reviewer reads.

Compare product-only, product plus the prior strict subtotal rule, and product
plus the union of parent-only and parent-plus-priced-child subtotal conventions.
Compare against all-digit review and both prior subtotal policies on the same
split. Count wrong full price lists, including when the constraints uniquely
allow an incorrect answer. Report product-only failures before drawing any
conclusion about subtotal policy. Real annotation fields besides the masked
position are given to the solver. This evaluates the reliability of the
document arithmetic under that condition.
