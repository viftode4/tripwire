const runForm = document.querySelector('#run');
const reviewForm = document.querySelector('#review');
const outcome = document.querySelector('#outcome');
const digit = document.querySelector('#digit');
const trace = document.querySelector('#trace');
const rawDetails = document.querySelector('#raw-details');
const customReceipt = document.querySelector('#custom-receipt');
const mode = document.querySelector('#mode');
const formats = new Intl.NumberFormat('en');
let run;
let pendingRow;

function eventText(event) {
  if (event.ev === 'fault') {
    return `${event.step} · attempt ${event.attempt + 1} · ${event.kind}`;
  }
  if (event.step.startsWith('read_line_')) {
    return `Read line ${event.step.split('_').at(-1)} · thousands digit ${event.out}`;
  }
  if (event.step === 'review_prices' && event.out.status === 'review_required') {
    return `Review requested for line ${event.out.row + 1}`;
  }
  if (event.via === 'fallback') {
    return 'Read evidence · fallback accepted';
  }
  return `${event.step} · accepted on attempt ${event.attempt + 1}`;
}

async function requestReceipt(input) {
  const response = await fetch('/api/run', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(input)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

async function execute() {
  const buttons = document.querySelectorAll('button');
  buttons.forEach(button => { button.disabled = true; });
  try {
    const data = await (window.runReceipt || requestReceipt)(run);
    if (!data.ok) throw new Error(data.error);
    trace.replaceChildren(...data.trace.map(event => {
      const row = document.createElement('li');
      row.className = event.ev;
      row.textContent = eventText(event);
      return row;
    }));
    document.querySelector('#raw').textContent = JSON.stringify(data, null, 2);
    rawDetails.hidden = false;
    const review = data.review;
    if (review.status === 'review_required') {
      pendingRow = review.row;
      outcome.textContent = 'Waiting for source review.';
      document.querySelector('#digit-label').textContent = `Printed thousands digit for line ${pendingRow + 1}`;
      reviewForm.hidden = false;
      digit.value = '';
      digit.focus();
    } else {
      reviewForm.hidden = true;
      const prices = review.prices.map(price => formats.format(price)).join(' / ');
      const accuracy = review.exact_lines === undefined
        ? '' : ` · ${review.exact_lines}/${review.prices.length} exact`;
      outcome.textContent = `${prices} IDR${accuracy} · ${review.digit_reads} digit read(s) · ${data.tool_calls} runtime calls`;
    }
  } catch (error) {
    outcome.textContent = `Run failed. ${error.message}`;
  } finally {
    buttons.forEach(button => { button.disabled = false; });
  }
}

customReceipt.addEventListener('input', () => {
  mode.closest('label').hidden = Boolean(customReceipt.value.trim());
});

runForm.addEventListener('submit', event => {
  event.preventDefault();
  run = {answers: {}, failure_budget: Number(document.querySelector('#failure-budget').value)};
  for (const setting of ['policy', 'fault', 'mode']) {
    run[setting] = document.querySelector(`#${setting}`).value;
  }
  if (customReceipt.value.trim()) {
    run.receipt = customReceipt.value.trim();
    run.mode = 'manual';
  }
  reviewForm.hidden = true;
  trace.replaceChildren();
  rawDetails.hidden = true;
  outcome.textContent = 'Running receipt…';
  execute();
});

reviewForm.addEventListener('submit', event => {
  event.preventDefault();
  run.answers[pendingRow] = Number(digit.value);
  execute();
});
