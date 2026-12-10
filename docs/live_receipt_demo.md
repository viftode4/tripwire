# Tripwire receipt review demo

Start the demo with Python 3.10 or later.

    python3 receipt_demo.py

Open the address printed by the server, or build and start the same workflow
in Docker.

    docker build -t tripwire-receipt-demo .
    docker run --rm -p 127.0.0.1:8765:8765 tripwire-receipt-demo

The demo uses CORD-v2 train row 197 with one changed unit price and two
masked digits. It runs without a provider account. Faults are injected on
purpose, and the simulated source reader returns the recorded printed digit.
Manual review uses the digit supplied in the browser.

## Workflow

1. The browser sends the verification policy, injected reader fault and
   source review mode to the HTTP endpoint.
2. Tripwire runs the evidence reader as its first step. The output check
   rejects malformed records. A transient fault triggers a retry. If the
   primary tool exhausts its attempts, the fallback supplies the fixture
   through the same structural check.
3. The second step computes feasible line prices using the observed
   quantities and unit prices. It requests a source digit only when
   surviving prices still disagree. Source digit reads run through Tripwire
   too. In manual mode the workflow returns the requested line and replays
   with the supplied digits on the next request.
4. The response includes the resulting prices, distinct counts of source
   reads and runtime calls, and the actual runtime events. Exactness is
   measured against the printed fixture prices after release.

## Walkthrough

- Run **Exact products** with **First call times out**. Tripwire retries
  successfully, reads line 2 and incorrectly releases 20,455 IDR for line 1.
- Run **Rounding-aware products** with the same fault. Tripwire reads line 1
  and releases the correct 25,455 IDR, also with one digit read.
- Select **Primary unavailable** and **Enter requested digits**. Tripwire
  records four failed primary attempts, accepts the fallback and asks for
  line 1. Open the printed source and enter 5. The trace shows the fallback,
  source read and release. Expand **View trace JSON** to inspect the events.

The test fixture exercises runtime recovery and field verification. The
[paired benchmark](cord_rounding_result.md) measures price recovery on a
larger set of CORD-v2 annotations. The [live extraction audit](../README.md#results-reproducible)
records a separate experiment that used a model provider.

## Bring your own receipt

Open **Use your own receipt** and enter quantity, unit price, and visible line
price in whole IDR. Use `?` for an unknown thousands digit. Include a subtotal
only when it equals the sum of the line prices before adjustments. Use
**Failed checks allowed** to set the budget for potentially wrong product or
subtotal checks. Use the printed receipt to answer any digit requests.
Exact-field scoring is available for the CORD sample, where the printed
prices are recorded.

Try this synthetic example of unit prices rounded to whole IDR:

    2 1201 ?401
    2 1701 ?401
    subtotal 5802

The rounding-aware policy releases 2,401 and 3,401 IDR without digit reads.
The exact-product policy requests both digits and releases the same prices
after you enter 2 and 3.

To see why the failure budget matters, enter `1 10000 1?000` and
`subtotal 10000` on separate lines, with an original printed price of
11,000 IDR. Allowing one failure releases 10,000 IDR. Allowing two asks for
the thousands digit, and entering 1 releases 11,000 IDR. The
[two-field replay](cord_two_fault_result.md) measures this failure family
and includes a clean control.

## Browser build

The GitHub Pages build runs the same Python workflow inside a browser worker.
It uses [Pyodide 0.27.7](https://pyodide.org/en/0.27.7/) to run Python and
downloads only the runtime and a small source bundle. No provider keys or
receipt uploads are needed. Build the site with:

    python3 build_pages.py /tmp/tripwire-pages
    python3 -m http.server 8767 --directory /tmp/tripwire-pages
