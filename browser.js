let engine;

window.runReceipt = input => {
  if (!engine) engine = new Worker('./worker.js');
  return new Promise((resolve, reject) => {
    engine.onmessage = ({ data }) => {
      if (data.error) reject(new Error(data.error));
      else resolve(data);
    };
    engine.onerror = error => {
      engine.terminate();
      engine = undefined;
      reject(new Error(error.message || 'The browser runtime could not load'));
    };
    engine.postMessage(input);
  });
};
