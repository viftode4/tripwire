# Tripwire

**Catch wrong receipt prices before they enter the books.**

A receipt reader returned 20,455 IDR for a line printed as 25,455 IDR.
Another line on the same receipt differed from quantity times unit price
by just 1 IDR because the printed unit price was rounded. An exact
arithmetic check spent its error allowance on the rounding difference.
It let the actual error through.

Tripwire uses a run trace and the receipt itself to decide what to verify.
The runtime checks reader output, retries failed calls, switches to a
fallback if the primary tool stays unavailable, and records the outcome.
Its rounding-aware receipt policy keeps feasible line prices and requests
a source digit only where the surviving possibilities still disagree.

Try the interactive receipt. Set the primary reader to unavailable and
choose manual review. Tripwire records the failed calls, accepts the
fallback, and asks for the thousands digit of line 1. Enter 5 from the
printed source to recover all three prices. The demonstration uses a
recorded CORD-v2 receipt with injected faults. The trace comes from the
same Python workflow as the Docker build.

On 10,034 single-digit substitutions in previously examined CORD-v2
annotations, the rounding-aware policy recovered all 30,634 parent line
prices with 14,953 simulated digit reads. The exact-product policy
missed 18 prices and used 14,993 reads. Full review used 29,221 reads.
The benchmark measures parent-price verification with a known mask and
simulated source reads.

[Interactive build](https://viftode4.github.io/tripwire/) ·
[Technical walkthrough](https://viftode4.github.io/tripwire/tripwire-walkthrough.mp4) ·
[Source and setup](https://github.com/viftode4/tripwire) ·
[Architecture and walkthrough](https://github.com/viftode4/tripwire/blob/master/docs/live_receipt_demo.md) ·
[Paired benchmark](https://github.com/viftode4/tripwire/blob/master/docs/cord_rounding_result.md)

The receipt annotations come from [CORD-v2](https://github.com/clovaai/cord).
The browser build runs Python with [Pyodide](https://pyodide.org/en/0.27.7/).
The separate extraction audit used Groq GPT-OSS 120B. The interactive
fixture needs no model account.

Made by SLIME
